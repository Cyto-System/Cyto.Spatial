"""Frozen inference architecture and verified SafeTensors loading."""

import hashlib
from importlib.resources import files
import json
from pathlib import Path

import torch
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

from ._blocks import RMSNorm, RotaryEmbedding2D, TransformerBlock

ASSETS = files("sudoku_st").joinpath("assets")
MANIFEST = json.loads(ASSETS.joinpath("manifest.json").read_text(encoding="utf-8"))


class Tokenizer(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(MANIFEST["gene_slots"], 512), nn.BatchNorm1d(512), nn.ReLU(),
            nn.Linear(512, 256), nn.BatchNorm1d(256), nn.ReLU(), nn.Linear(256, 128),
        )
        self.register_buffer("codebooks", torch.empty(2, 256, 128))

    def forward(self, counts):
        return self.encoder(counts)

    def codes(self, latent):
        first, second = self.codebooks.unbind(0)
        a = (F.normalize(latent, dim=-1) @ first.T).argmax(-1)
        residual = latent - first[a]
        # Squared Euclidean distance up to a term independent of the code.
        b = (2 * (residual @ second.T) - second.square().sum(-1)).argmax(-1)
        return torch.stack((a, b), dim=-1)


class SpatialModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = nn.Module()
        for level in range(2):
            self.embedding.register_buffer(f"codebook_{level}", torch.empty(258, 128))
        self.embedding.proj = nn.Linear(128, 256, bias=False)
        rope = RotaryEmbedding2D(32)
        self.blocks = nn.ModuleList(TransformerBlock(256, 8, 1024, rope) for _ in range(10))
        self.norm = RMSNorm(256)
        self.heads = nn.ModuleList(nn.Linear(256, 256, bias=False) for _ in range(2))
        self.mask_token_emb = nn.Parameter(torch.empty(1, 1, 256))

    def encode(self, latent, coords, valid=None, masked=None):
        x = self.embedding.proj(latent)
        if masked is not None:
            x = torch.where(masked[..., None], self.mask_token_emb, x)
        bias = None if valid is None else (~valid[:, None, None, :]).float() * torch.finfo(torch.float32).min
        for block in self.blocks:
            x = block(x, coords, bias)
        return self.norm(x)

    def forward(self, latent, coords, masked):
        hidden = self.encode(latent, coords, masked=masked)
        return tuple(head(hidden) for head in self.heads)

    def code_vectors(self, codes):
        return self.embedding.codebook_0[codes[..., 0]] + self.embedding.codebook_1[codes[..., 1]]


class Sudoku(nn.Module):
    def __init__(self):
        super().__init__()
        self.tokenizer = Tokenizer()
        self.spatial = SpatialModel()

    @property
    def device(self):
        return self.tokenizer.codebooks.device


def _check(path, expected):
    if not path.is_file():
        raise FileNotFoundError(f"Weight file not found: {path}")
    actual = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            actual.update(block)
    if path.stat().st_size != expected["bytes"] or actual.hexdigest() != expected["sha256"]:
        raise ValueError(f"Weight checksum mismatch: {path.name}; use the matched release pair.")


def load_model(*, weights_dir=None, hf_repo=None, revision=None, device="cpu"):
    """Load the published, matched pair from a local directory or a Hub model repo."""
    if (weights_dir is None) == (hf_repo is None) or (revision is not None and hf_repo is None):
        raise ValueError("Set exactly one of weights_dir or hf_repo; revision is only for hf_repo.")
    if hf_repo is not None:
        from huggingface_hub import hf_hub_download

    states = {}
    for name, expected in MANIFEST["files"].items():
        path = (Path(weights_dir) / name if weights_dir is not None else
                Path(hf_hub_download(repo_id=hf_repo, filename=name, revision=revision)))
        _check(path, expected)
        states[name] = load_file(str(path), device="cpu")
    model = Sudoku()
    model.tokenizer.load_state_dict(states["tokenizer.safetensors"], strict=True)
    model.spatial.load_state_dict(states["spatial_model.safetensors"], strict=True)
    for level, table in enumerate(model.tokenizer.codebooks):
        if not torch.equal(table, getattr(model.spatial.embedding, f"codebook_{level}")[:256]):
            raise ValueError("Tokenizer and spatial model codebooks do not match.")
    return model.eval().requires_grad_(False).to(device)
