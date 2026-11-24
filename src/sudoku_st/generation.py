"""Greedy masked-state generation at supplied positions."""

import numpy as np
import torch
from .data import pitch_um


@torch.inference_mode()
def generate(model, counts, xy, target, *, pitch=None, steps=32, batch_size=128, max_cells=1000):
    target = np.asarray(target, dtype=bool)
    if target.shape != (len(xy),) or not target.any() or target.all():
        raise ValueError("A window must contain both visible cells and masked target cells.")
    if steps < 1 or len(xy) > max_cells:
        raise ValueError("Use positive decoding steps and a window within the cell limit.")
    pitch = pitch_um(xy, pitch)
    visible = np.flatnonzero(~target)
    latent = torch.zeros((1, len(xy), 128), device=model.device)
    latent[0, visible] = counts.encode(model.tokenizer, visible, batch_size).to(model.device)
    coords = torch.tensor((xy - xy[0]) / pitch, dtype=torch.float32, device=model.device)[None]
    masked = torch.as_tensor(target.copy(), device=model.device)
    codes = torch.full((len(xy), 2), -1, dtype=torch.long, device=model.device)
    confidence = torch.full((len(xy),), float("nan"), device=model.device)
    base, rem = divmod(int(target.sum()), steps)
    for step in range(steps):
        commit = base + (step >= steps - rem)
        if not commit:
            continue
        logits = model.spatial(latent, coords, masked[None])
        pred = torch.stack([head[0].argmax(-1) for head in logits], dim=-1)
        probs = [head[0].float().softmax(-1).gather(-1, pred[:, q:q + 1]).squeeze(-1)
                 for q, head in enumerate(logits)]
        joint = (probs[0] * probs[1]).masked_fill(~masked, -torch.inf)
        idx = torch.topk(joint, commit).indices
        codes[idx], confidence[idx] = pred[idx], joint[idx]
        latent[0, idx] = model.spatial.code_vectors(pred[idx])
        masked[idx] = False
    return codes.cpu().numpy(), confidence.cpu().numpy(), pitch
