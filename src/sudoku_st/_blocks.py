"""Spatial backbone blocks for the released axial RoPE checkpoint."""

import torch
from torch import nn
from torch.nn import functional as F


class RMSNorm(nn.Module):
    def __init__(self, dim, eps=1e-5):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(dim))
        self.eps = eps

    def forward(self, x):
        norm = x.float().pow(2).mean(-1, keepdim=True)
        x = x * torch.rsqrt(norm + self.eps)
        return (self.weight * x).to(x.dtype)


class RotaryEmbedding2D(nn.Module):
    def __init__(self, head_dim, theta=10.0):
        super().__init__()
        quarter = head_dim // 4
        self.register_buffer("inv_freq", 1 / (theta ** (torch.arange(quarter, dtype=torch.float32) / quarter)))

    def forward(self, q, k, coords):
        freqs = [torch.einsum("bl,f->blf", axis.float(), self.inv_freq) for axis in coords.unbind(-1)]
        angles = torch.cat(freqs * 2, dim=-1)[:, None]
        cos, sin = angles.cos(), angles.sin()

        def rotate(x):
            a, b = x.chunk(2, dim=-1)
            return (x * cos + torch.cat((-b, a), dim=-1) * sin).to(x.dtype)

        return rotate(q), rotate(k)


class TransformerBlock(nn.Module):
    def __init__(self, d_model, n_heads, mlp_hidden, rope):
        super().__init__()
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.rope = rope
        self.attn_norm = RMSNorm(d_model)
        self.q_proj = nn.Linear(d_model, d_model, bias=False)
        self.k_proj = nn.Linear(d_model, d_model, bias=False)
        self.v_proj = nn.Linear(d_model, d_model, bias=False)
        self.attn_out = nn.Linear(d_model, d_model, bias=False)
        self.ff_norm = RMSNorm(d_model)
        self.ff_gate = nn.Linear(d_model, mlp_hidden, bias=False)
        self.ff_up = nn.Linear(d_model, mlp_hidden, bias=False)
        self.ff_out = nn.Linear(mlp_hidden, d_model, bias=False)

    def forward(self, x, coords, attn_mask=None):
        B, L, D = x.shape
        h = self.attn_norm(x)
        q = self.q_proj(h).view(B, L, self.n_heads, self.head_dim).transpose(1, 2)
        k = self.k_proj(h).view(B, L, self.n_heads, self.head_dim).transpose(1, 2)
        v = self.v_proj(h).view(B, L, self.n_heads, self.head_dim).transpose(1, 2)
        q, k = self.rope(q, k, coords)
        att = F.scaled_dot_product_attention(q, k, v, attn_mask=attn_mask, is_causal=False)
        att = att.transpose(1, 2).contiguous().view(B, L, D)
        x = x + self.attn_out(att)
        h = self.ff_norm(x)
        x = x + self.ff_out(F.silu(self.ff_gate(h)) * self.ff_up(h))
        return x
