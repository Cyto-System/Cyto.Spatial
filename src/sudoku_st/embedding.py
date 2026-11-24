"""Contextual cell and pooled neighborhood representations."""

import numpy as np
from scipy.spatial import cKDTree
import torch

from .data import pitch_um


@torch.inference_mode()
def embeddings(model, latent, xy, *, radius_um, pitch=None, batch_size=8, max_neighbors=1000):
    if not np.isfinite(radius_um) or radius_um <= 0 or min(batch_size, max_neighbors) < 1:
        raise ValueError("Radius, batch size and max neighbors must be positive.")
    tree = cKDTree(xy)
    pitch = pitch_um(xy, pitch, tree=tree)
    cell = np.empty((len(xy), 256), dtype=np.float32)
    niche = np.empty_like(cell)
    sizes = np.empty(len(xy), dtype=np.int64)
    clipped = 0
    for start in range(0, len(xy), batch_size):
        stop = min(start + batch_size, len(xy))
        ns = []
        for i, neighbors in enumerate(tree.query_ball_point(xy[start:stop], radius_um), start):
            idx = np.asarray(neighbors, dtype=np.int64)
            idx = idx[idx != i]
            delta = xy[idx] - xy[i]
            order = np.lexsort((idx, np.einsum("ij,ij->i", delta, delta)))
            clipped += len(idx) + 1 > max_neighbors
            ns.append(np.r_[i, idx[order[:max_neighbors - 1]]])
        width = max(map(len, ns))
        coords = torch.zeros(len(ns), width, 2)
        z = torch.zeros(len(ns), width, 128)
        valid = torch.zeros(len(ns), width, dtype=torch.bool)
        for j, idx in enumerate(ns):
            n = len(idx)
            coords[j, :n] = torch.from_numpy(((xy[idx] - xy[idx[0]]) / pitch).astype(np.float32))
            z[j, :n], valid[j, :n] = latent[idx], True
            sizes[start + j] = n
        valid = valid.to(model.device)
        hidden = model.spatial.encode(z.to(model.device), coords.to(model.device), valid)
        cell[start:stop] = hidden[:, 0].cpu().numpy()
        niche[start:stop] = ((hidden * valid[..., None]).sum(1) / valid.sum(1, keepdim=True)).cpu().numpy()
    return cell, niche, sizes, pitch, clipped
