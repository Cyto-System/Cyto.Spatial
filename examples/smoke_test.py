"""Synthetic end-to-end test using the published weight pair, never study data."""

import argparse
from contextlib import redirect_stdout
from importlib.resources import files
from io import StringIO
import json
from pathlib import Path
import tempfile

import anndata as ad
import numpy as np
import pandas as pd
from scipy import sparse

from sudoku_st.cli import main


def run(*args):
    stdout = StringIO()
    with redirect_stdout(stdout):
        main(list(map(str, args)))
    return json.loads(stdout.getvalue())


def test(weights, folder):
    rng = np.random.default_rng(28)
    gene_map = pd.read_csv(files("sudoku_st").joinpath("assets", "gene_map.csv"))
    labels = np.repeat(["A", "B", "C"], 10)
    ids = np.array([f"cell_{i}" for i in range(len(labels))])
    target = np.arange(len(ids)) % 3 == 0
    obs = pd.DataFrame({"cell_type": labels, "is_target": target}, index=ids)
    coordinates = rng.uniform(0, 200, size=(len(ids), 2))
    var = pd.DataFrame(index=gene_map.human)
    counts = sparse.random(len(ids), len(var), density=0.025, format="csr", random_state=28,
                           data_rvs=lambda n: rng.integers(1, 8, n)).astype(np.int32)
    input_a, input_b = folder / "a.h5ad", folder / "b.h5ad"
    ad.AnnData(counts, obs=obs, var=var, obsm={"spatial": coordinates}).write_h5ad(input_a)
    changed = counts.tolil()
    # Negative values on masked rows would fail the raw counts check if those rows were encoded.
    changed[target, :20] = -1000
    ad.AnnData(changed.toarray(), obs=obs, var=var, obsm={"spatial": coordinates}).write_h5ad(input_b)
    common = ("--weights-dir", weights, "--species", "human", "--cpu-threads", 2)
    a = (*common, "--input", input_a)
    b = (*common, "--input", input_b)
    e_a = folder / "a.npz"
    assert run("embed", *a, "--out", e_a)["gene_coverage"] == 1
    with np.load(e_a, allow_pickle=False) as data:
        assert data["niche"].shape == (len(ids), 256)
        assert data["codes"].shape == (len(ids), 2)
    for level in ("region", "band", "cell-type"):
        output = folder / (level + ".csv")
        stats = run("cluster", *a, "--level", level, "--n-clusters", 3, "--label-key", "cell_type", "--out", output)
        assert stats["scored_cells"] == len(ids) and -1 <= stats["ari"] <= 1
        assert len(pd.read_csv(output)) == len(ids)
    run("cluster", *a, "--method", "kmeans", "--n-clusters", 3, "--out", folder / "kmeans.csv")
    g_a, g_b = folder / "gen_a.csv", folder / "gen_b.csv"
    assert run("generate", *a, "--out", g_a)["masked_cells"] == int(target.sum())
    run("generate", *b, "--out", g_b)
    result = pd.read_csv(g_a)
    pd.testing.assert_frame_equal(result, pd.read_csv(g_b))
    assert result.cell_id.tolist() == ids[target].tolist()
    assert result[["code0", "code1"]].ge(0).all().all() and result[["code0", "code1"]].lt(256).all().all()
    assert result.confidence.between(0, 1).all()

    # A separate synthetic section emulates an independent annotated reference.
    ref = folder / "reference.h5ad"
    rid = np.array([f"ref_{i}" for i in range(len(ids))])
    ref_obs = pd.DataFrame(index=rid)
    ad.AnnData(counts[::-1].toarray(), obs=ref_obs, var=var,
               obsm={"spatial": coordinates[::-1]}).write_h5ad(ref)
    e_ref = folder / "reference.npz"
    run("embed", *common, "--input", ref, "--out", e_ref)
    q = folder / "query.csv"
    pd.DataFrame({"cell_id": rid[:3]}).to_csv(q, index=False)
    truth = folder / "truth.csv"
    pd.DataFrame({"cell_id": ids, "score": labels == "A"}).assign(score=lambda x: x.score.astype(int)).to_csv(truth, index=False)
    for metric in ("ap", "pearson"):
        val = run("retrieve", "--query-embeddings", e_ref, "--candidate-embeddings", e_a, "--query-cells", q,
                  "--truth", truth, "--metric", metric, "--out", folder / (metric + ".csv"))
        assert val["scored_candidates"] == len(ids) and -1 <= val[metric] <= 1
    ref_labels = folder / "reference_labels.csv"
    pd.DataFrame({"cell_id": rid, "label": labels[::-1]}).to_csv(ref_labels, index=False)
    code_labels = folder / "code_labels.csv"
    assert run("code-map", "--embeddings", e_ref, "--reference-labels", ref_labels,
               "--out", code_labels)["mapped_code_pairs"] > 0
    mapped = run("generate", *a, "--code-labels", code_labels, "--label-key", "cell_type",
                 "--out", folder / "gen_labels.csv")
    assert mapped["scored_cells"] == target.sum() and 0 <= mapped["accuracy"] <= 1
    try:
        run("generate", *a, "--out", input_a)
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("The existing input file should be protected from output overwrite")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights-dir", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="sudoku-smoke-") as tmp:
        test(args.weights_dir, Path(tmp))
    print("SUDOKU smoke test passed.")
