"""Command-line entry points. All dataset files are opened read-only."""

import argparse
import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import torch

from .data import Counts, coordinates
from .embedding import embeddings
from .generation import generate
from .model import load_model
from .readouts import cluster, clustering_scores, label_predictions, retrieval_metric, retrieval_scores

PRESETS = {"region": (100.0, "niche"), "band": (50.0, "niche"), "cell-type": (50.0, "cell")}


def _write(path, func):
    path = Path(path)
    # Do not overwrite inputs or previous results, including via symlinks.
    with path.open("xb") as stream:
        func(stream)


def _csv(path, result):
    _write(path, lambda stream: result.to_csv(stream, index=False))


def _codes(tokenizer, latent, batch_size):
    with torch.inference_mode():
        return torch.cat([tokenizer.codes(part.to(tokenizer.codebooks.device)).cpu()
                          for part in latent.split(batch_size)]).numpy()


def _embed(args, adata, counts, xy, model):
    radius, readout = PRESETS.get(getattr(args, "level", None), (150.0, "niche"))
    if args.radius_um is not None:
        radius = args.radius_um
    if getattr(args, "readout", None) is not None:
        readout = args.readout
    latent = counts.encode(model.tokenizer, batch_size=args.expr_batch)
    cell, niche, sizes, pitch, clipped = embeddings(
        model, latent, xy, radius_um=radius, pitch=args.pitch_um,
        batch_size=args.neighborhood_batch, max_neighbors=args.max_neighbors,
    )
    info = {"cells": adata.n_obs, "radius_um": radius, "pitch_um": pitch, "clipped_neighborhoods": clipped}
    cell_ids = np.asarray(adata.obs_names, dtype=str)
    if args.task == "embed":
        codes = _codes(model.tokenizer, latent, args.expr_batch)
        _write(args.out, lambda stream: np.savez_compressed(
            stream, ids=cell_ids, cell=cell, niche=niche, latent=latent.numpy(), codes=codes,
            neighbors=sizes, radius_um=radius, pitch_um=pitch))
        return info
    ids, resolution = cluster(cell if readout == "cell" else niche, method=args.method,
                              n_clusters=args.n_clusters, neighbors=args.neighbors, resolution=args.resolution,
                              seed=args.seed)
    info.update({"level": args.level, "readout": readout, "method": args.method,
                 "clusters": int(len(np.unique(ids))), "resolution": resolution})
    if args.label_key:
        info.update(clustering_scores(adata.obs[args.label_key], ids, args.min_class_cells, args.min_class_fraction))
    _csv(args.out, pd.DataFrame({"cell_id": cell_ids, "cluster": ids, "neighborhood_size": sizes}))
    return info


def _table(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def _generate(args, adata, counts, xy, model):
    raw = adata.obs[args.mask_key].astype(str).str.lower()
    if not raw.isin(["true", "false", "0", "1"]).all():
        raise ValueError("Use boolean or 0/1 values for the target mask column.")
    target = raw.isin(["true", "1"]).to_numpy()
    codes, conf, pitch = generate(model, counts, xy, target, pitch=args.pitch_um, steps=args.steps,
                                  batch_size=args.expr_batch, max_cells=args.max_cells)
    result = pd.DataFrame({"cell_id": np.asarray(adata.obs_names)[target], "code0": codes[target, 0],
                           "code1": codes[target, 1], "confidence": conf[target]})
    info = {"masked_cells": int(target.sum()), "pitch_um": pitch, "decode_steps": args.steps}
    if args.code_labels:
        pred = label_predictions(codes[target], _table(args.code_labels))
        result["predicted_label"] = pred
        info["mapped_fraction"] = float(pred.notna().mean())
        if args.label_key:
            truth = adata.obs[args.label_key][target].astype("string").reset_index(drop=True)
            scored = truth.notna() & truth.fillna("").str.strip().ne("")
            if not scored.any():
                raise ValueError("No target cells have an evaluation label.")
            info.update(scored_cells=int(scored.sum()), accuracy=float(pred.eq(truth).fillna(False)[scored].mean()))
    _csv(args.out, result)
    return info


def _read_embedding(path, readout):
    with np.load(path, allow_pickle=False) as data:
        ids = data["ids"].astype(str)
        f = data[readout]
        radius = float(data["radius_um"])
    if ids.ndim != 1 or f.shape != (len(ids), 256) or len(set(ids)) != len(ids) or not np.isfinite(f).all():
        raise ValueError("Invalid embedding archive; use an output of 'embed'.")
    return ids, f, radius


def _retrieve(args):
    if Path(args.query_embeddings).resolve() == Path(args.candidate_embeddings).resolve():
        raise ValueError("Use distinct query and candidate embedding archives for cross-section retrieval.")
    q_ids, q, q_radius = _read_embedding(args.query_embeddings, args.readout)
    c_ids, c, c_radius = _read_embedding(args.candidate_embeddings, args.readout)
    if q_radius != c_radius:
        raise ValueError("Use the same readout radius for query and candidate embeddings.")
    cell_ids = _table(args.query_cells)["cell_id"]
    if cell_ids.empty or not cell_ids.is_unique:
        raise ValueError("Query cells CSV must have unique, nonempty rows.")
    index = pd.Index(q_ids).get_indexer(cell_ids)
    if (index < 0).any():
        raise ValueError("A query ID is absent from the query embedding archive.")
    scores = retrieval_scores(q[index], c)
    result = pd.DataFrame({"cell_id": c_ids, "cosine_similarity": scores})
    info = {"candidates": len(c_ids), "query_cells": len(index)}
    if args.truth:
        truth = _table(args.truth)
        if truth.empty or not truth["cell_id"].is_unique:
            raise ValueError("Truth needs unique candidate cell IDs.")
        idx = pd.Index(c_ids).get_indexer(truth["cell_id"])
        if (idx < 0).any():
            raise ValueError("A ground truth ID is absent from the candidate archive.")
        info.update(scored_candidates=len(idx))
        info[args.metric] = retrieval_metric(scores[idx], truth["score"], args.metric)
    _csv(args.out, result.sort_values("cosine_similarity", ascending=False, kind="stable"))
    return info


def _code_map(args):
    # Label lookup only: simple counts on a separate annotated reference, no model updates.
    with np.load(args.embeddings, allow_pickle=False) as data:
        ids, codes = data["ids"].astype(str), data["codes"]
    if codes.shape != (len(ids), 2) or not np.issubdtype(codes.dtype, np.integer) or np.any((codes < 0) | (codes > 255)):
        raise ValueError("Invalid codes archive; use the output of 'embed'.")
    labels = _table(args.reference_labels)
    if labels.empty or not labels["cell_id"].is_unique or labels["label"].str.strip().eq("").any():
        raise ValueError("Use nonempty reference labels and unique cell IDs.")
    idx = pd.Index(ids).get_indexer(labels["cell_id"])
    if (idx < 0).any():
        raise ValueError("A label ID is absent from the reference embedding archive.")
    frame = labels[["label"]].assign(code0=codes[idx, 0], code1=codes[idx, 1])
    freq = frame.groupby(["code0", "code1", "label"], sort=False).size().rename("votes").reset_index()
    mapping = freq.sort_values(["votes", "label"], ascending=[False, True]).drop_duplicates(["code0", "code1"])
    _csv(args.out, mapping[["code0", "code1", "label"]].sort_values(["code0", "code1"]))
    return {"reference_cells": len(idx), "mapped_code_pairs": len(mapping)}


def _common(cmd):
    weights = cmd.add_mutually_exclusive_group(required=True)
    weights.add_argument("--weights-dir", type=Path, help="Local directory containing both SafeTensors files")
    weights.add_argument("--hf-repo", help="Hugging Face model repo, e.g. OWNER/REPO")
    cmd.add_argument("--revision", help="Optional Hub commit SHA or tag")
    cmd.add_argument("--input", required=True, type=Path, help="Single-section (or single-window) H5AD")
    cmd.add_argument("--species", required=True, choices=("human", "mouse"))
    cmd.add_argument("--gene-id-col", help="Column in .var containing Ensembl IDs (default: .var_names)")
    cmd.add_argument("--min-gene-coverage", type=float, default=0.5)
    cmd.add_argument("--coord-scale-um", type=float, default=1.0)
    cmd.add_argument("--pitch-um", type=float)
    cmd.add_argument("--device", default="cpu")
    cmd.add_argument("--cpu-threads", type=int, default=4)
    cmd.add_argument("--expr-batch", type=int, default=128)
    cmd.add_argument("--out", required=True, type=Path)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sudoku-st")
    tasks = parser.add_subparsers(dest="task", required=True)
    emb = tasks.add_parser("embed", help="Export cell/niche embeddings and tokenizer codes")
    clu = tasks.add_parser("cluster", help="Cluster one section and optionally compute ARI/NMI")
    for cmd in (emb, clu):
        _common(cmd)
        cmd.add_argument("--radius-um", type=float)
        cmd.add_argument("--neighborhood-batch", type=int, default=8)
        cmd.add_argument("--max-neighbors", type=int, default=1000, help="Includes the center cell")
    clu.add_argument("--level", choices=tuple(PRESETS), default="cell-type")
    clu.add_argument("--readout", choices=("cell", "niche"))
    clu.add_argument("--method", choices=("leiden", "kmeans"), default="leiden")
    clu.add_argument("--n-clusters", type=int)
    clu.add_argument("--neighbors", type=int, default=15)
    clu.add_argument("--resolution", type=float, default=1.0)
    clu.add_argument("--seed", type=int, default=0)
    clu.add_argument("--label-key", help="Optional truth column in .obs for scoring only")
    clu.add_argument("--min-class-cells", type=int, default=1)
    clu.add_argument("--min-class-fraction", type=float, default=0.0)
    gen = tasks.add_parser("generate", help="Fill masked cell states at known positions")
    _common(gen)
    gen.add_argument("--mask-key", default="is_target")
    gen.add_argument("--steps", type=int, default=32)
    gen.add_argument("--max-cells", type=int, default=1000)
    gen.add_argument("--code-labels", type=Path)
    gen.add_argument("--label-key", help="Optional target truth column in .obs for scoring only")
    ret = tasks.add_parser("retrieve", help="Rank target niches by cross-section cosine similarity")
    ret.add_argument("--query-embeddings", type=Path, required=True)
    ret.add_argument("--candidate-embeddings", type=Path, required=True)
    ret.add_argument("--query-cells", type=Path, required=True)
    ret.add_argument("--readout", choices=("cell", "niche"), default="niche")
    ret.add_argument("--truth", type=Path)
    ret.add_argument("--metric", choices=("ap", "pearson"), default="ap")
    ret.add_argument("--out", type=Path, required=True)
    maps = tasks.add_parser("code-map", help="Make a code-to-label lookup from independent reference cells")
    maps.add_argument("--embeddings", type=Path, required=True)
    maps.add_argument("--reference-labels", type=Path, required=True)
    maps.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("Output already exists; choose a new path.")
        if args.task == "retrieve":
            info = _retrieve(args)
        elif args.task == "code-map":
            info = _code_map(args)
        else:
            if min(args.cpu_threads, args.expr_batch) < 1:
                raise ValueError("Thread count and expression batch size must be positive.")
            if args.task == "generate" and args.label_key and not args.code_labels:
                raise ValueError("Generation label evaluation requires a code-to-label table.")
            if args.task == "cluster" and (args.min_class_cells < 1 or not 0 <= args.min_class_fraction <= 1):
                raise ValueError("Invalid minimum class count or fraction.")
            torch.set_num_threads(args.cpu_threads)
            model = load_model(weights_dir=args.weights_dir, hf_repo=args.hf_repo, revision=args.revision, device=args.device)
            adata = ad.read_h5ad(args.input, backed="r")
            try:
                counts = Counts(adata, args.species, args.gene_id_col, args.min_gene_coverage)
                xy = coordinates(adata, args.coord_scale_um)
                runner = _generate if args.task == "generate" else _embed
                info = runner(args, adata, counts, xy, model)
                info["gene_coverage"] = counts.coverage
            finally:
                adata.file.close()
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"sudoku-st: {exc}\n")
    print(json.dumps(info, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
