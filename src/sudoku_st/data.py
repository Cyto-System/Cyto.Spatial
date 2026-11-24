"""Read-only AnnData inputs and exact Ensembl-slot matching."""

import csv
import hashlib
import io

import numpy as np
from scipy import sparse
from scipy.spatial import cKDTree
import torch

from .model import ASSETS, MANIFEST


def coordinates(adata, scale):
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("--coord-scale-um must be positive and finite.")
    if {"x", "y"}.issubset(adata.obs.columns):
        raw = adata.obs[["x", "y"]].to_numpy()
    elif "spatial" in adata.obsm:
        raw = adata.obsm["spatial"]
    else:
        raise ValueError("Set obs['x']/obs['y'] or obsm['spatial'].")
    xy = np.asarray(raw, dtype=np.float64) * scale
    if xy.shape != (adata.n_obs, 2) or not np.isfinite(xy).all() or adata.n_obs == 0:
        raise ValueError("Expected nonempty finite N×2 cell coordinates.")
    return xy


def pitch_um(xy, supplied=None, tree=None):
    if supplied is not None:
        if not np.isfinite(supplied) or supplied <= 0:
            raise ValueError("--pitch-um must be positive and finite.")
        return supplied
    tree = cKDTree(xy) if tree is None else tree
    nearest = tree.query(xy, k=2)[0][:, 1]
    nearest = nearest[np.isfinite(nearest) & (nearest > 0)]
    if len(nearest) == 0:
        raise ValueError("Cannot infer pitch from these coordinates; supply --pitch-um.")
    return float(np.median(nearest))


class Counts:
    def __init__(self, adata, species, gene_id_col=None, min_coverage=0.5):
        if not adata.obs_names.is_unique:
            raise ValueError("AnnData obs_names must contain unique cell IDs.")
        if species not in {"human", "mouse"} or not 0 < min_coverage <= 1:
            raise ValueError("Use human or mouse and set gene coverage in (0, 1].")
        raw = ASSETS.joinpath("gene_map.csv").read_bytes()
        if hashlib.sha256(raw).hexdigest() != MANIFEST["gene_map_sha256"]:
            raise ValueError("Bundled gene slot map checksum mismatch.")
        table = {row[species]: int(row["slot"]) for row in csv.DictReader(io.StringIO(raw.decode()))}
        ids = adata.var_names if gene_id_col is None else adata.var[gene_id_col]
        seen = set()
        self.columns, self.slots = [], []
        for col, gene in enumerate(ids):
            slot = table.get(str(gene))
            if slot is not None and slot not in seen:
                self.columns.append(col)
                self.slots.append(slot)
                seen.add(slot)
        self.n_genes = MANIFEST["gene_slots"]
        self.coverage = len(seen) / self.n_genes
        if self.coverage < min_coverage:
            raise ValueError(f"Mapped {len(seen)}/{self.n_genes} gene slots ({self.coverage:.1%}), below "
                             f"{min_coverage:.1%}. Check species, Ensembl IDs or gene panel coverage.")
        self.adata = adata

    @torch.inference_mode()
    def encode(self, tokenizer, rows=None, batch_size=128):
        rows = np.arange(self.adata.n_obs) if rows is None else np.asarray(rows, dtype=np.int64)
        if batch_size < 1 or rows.ndim != 1 or np.any(rows < 0) or np.any(rows >= self.adata.n_obs):
            raise ValueError("Invalid expression batch size or row list.")
        if rows.size > 1 and np.any(rows[1:] <= rows[:-1]):
            raise ValueError("Expression row indices must be strictly increasing.")
        device = tokenizer.codebooks.device
        out = []
        for start in range(0, len(rows), batch_size):
            current = rows[start:start + batch_size]
            matrix = self.adata.X[current, :][:, self.columns]
            if sparse.issparse(matrix):
                matrix = matrix.toarray()
            matrix = np.asarray(matrix, dtype=np.float32)
            if not np.isfinite(matrix).all() or np.any(matrix < 0) or np.any(matrix != np.floor(matrix)):
                raise ValueError("Mapped visible X values must be finite nonnegative integer raw counts.")
            mapped = np.zeros((len(current), self.n_genes), dtype=np.float32)
            mapped[:, self.slots] = matrix
            total = mapped.sum(axis=1, keepdims=True)
            np.log1p(mapped / np.maximum(total, 1.0) * 1e4, out=mapped)
            out.append(tokenizer(torch.from_numpy(mapped).to(device)).cpu())
        return torch.cat(out) if out else torch.empty((0, 128))
