"""Inference-time readouts and optional evaluation metrics."""

import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, average_precision_score, normalized_mutual_info_score
from sklearn.neighbors import kneighbors_graph


def cluster(features, *, method, n_clusters, neighbors, resolution, seed=0):
    if len(features) < 2 or neighbors < 1 or not np.isfinite(resolution) or resolution <= 0:
        raise ValueError("Clustering needs at least two rows and positive neighbors/resolution.")
    if n_clusters is not None and not 1 <= n_clusters <= len(features):
        raise ValueError("--n-clusters must be between 1 and the number of cells.")
    if method == "kmeans":
        if n_clusters is None:
            raise ValueError("K-means requires --n-clusters.")
        return KMeans(n_clusters=n_clusters, n_init=10, random_state=seed).fit_predict(features), None
    import random
    try:
        import igraph as ig
    except ImportError as exc:
        raise ValueError("Install the 'leiden' extra: python -m pip install '.[leiden]'") from exc
    adjacency = kneighbors_graph(features, min(neighbors, len(features) - 1), include_self=False)
    src, dst = adjacency.nonzero()
    edges = sorted({(min(a, b), max(a, b)) for a, b in zip(src.tolist(), dst.tolist())})
    graph = ig.Graph(n=len(features), edges=edges)
    summaries = []

    def run(value):
        ig.set_random_number_generator(random.Random(seed))
        try:
            ids = np.asarray(graph.community_leiden(objective_function="modularity",
                                                   resolution=value, n_iterations=4).membership)
        finally:
            ig.set_random_number_generator(None)
        summaries.append((ids, value))
        return len(np.unique(ids))

    run(resolution)
    if n_clusters is not None and len(np.unique(summaries[0][0])) != n_clusters:
        lo, hi = 0.0, max(1.0, resolution)
        for _ in range(16):
            if run(hi) >= n_clusters:
                break
            hi *= 2
        for _ in range(20):
            mid = (lo + hi) / 2
            k = run(mid)
            if k == n_clusters:
                break
            if k < n_clusters:
                lo = mid
            else:
                hi = mid
    return min(summaries, key=lambda x: abs(len(np.unique(x[0])) - n_clusters)) if n_clusters is not None else summaries[0]


def clustering_scores(labels, ids, min_class_cells=1, min_class_fraction=0.0):
    truth = pd.Series(labels, dtype="string").reset_index(drop=True)
    truth = truth.mask(truth.fillna("").str.strip().eq(""))
    sizes = truth.value_counts()
    keep = truth.isin(sizes[sizes >= max(min_class_cells, min_class_fraction * len(truth))].index)
    if truth[keep].nunique() < 2:
        raise ValueError("Need at least two eligible truth classes for ARI/NMI.")
    return {"scored_cells": int(keep.sum()), "ari": float(adjusted_rand_score(truth[keep], ids[keep])),
            "nmi": float(normalized_mutual_info_score(truth[keep], ids[keep]))}


def retrieval_scores(query, candidates):
    q = np.asarray(query, dtype=np.float64).mean(0)
    q_norm = np.linalg.norm(q)
    c = np.asarray(candidates, dtype=np.float64)
    c_norm = np.linalg.norm(c, axis=1)
    if q_norm == 0 or np.any(c_norm == 0):
        raise ValueError("Cosine retrieval is undefined for a zero vector.")
    return np.clip((c @ q) / (c_norm * q_norm), -1, 1)


def retrieval_metric(pred, truth, metric):
    truth = np.asarray(truth, dtype=float)
    if not np.isfinite(truth).all() or len(np.unique(truth)) < 2:
        raise ValueError("Retrieval truth must contain at least two distinct finite scores.")
    if metric == "ap":
        if not set(truth) <= {0.0, 1.0}:
            raise ValueError("AP requires 0/1 ground truth.")
        return float(average_precision_score(truth, pred))
    if np.ptp(pred) == 0:
        raise ValueError("Pearson r is undefined for constant similarities.")
    return float(pearsonr(pred, truth).statistic)


def label_predictions(codes, table):
    needed = ["code0", "code1", "label"]
    if not set(needed) <= set(table):
        raise ValueError("The code-to-label CSV needs code0,code1,label columns.")
    table = table[needed].copy()
    for col in needed[:2]:
        val = pd.to_numeric(table[col], errors="raise")
        if not (val.between(0, 255) & val.eq(np.floor(val))).all():
            raise ValueError("Code-to-label table codes must be integers in [0,255].")
        table[col] = val.astype(int)
    if (table.duplicated(needed[:2]).any() or table["label"].isna().any()
            or table["label"].str.strip().eq("").any()):
        raise ValueError("Each code pair must occur once and have a nonempty label.")
    labels = {(a, b): label for a, b, label in table.itertuples(index=False, name=None)}
    return pd.Series([labels.get(tuple(code), pd.NA) for code in codes], dtype="string")
