"""Frozen Stage 2D models. Shared routing for testing and standalone use."""

from functools import lru_cache
from mri import chart
from plane import radial_sections, single, observe, transform
from controlled import constrained
from votes import restore
from trial import torch, get, encode, score, decode, SEEDS
from infer import sample_volume
import numpy as np


@lru_cache(None)
def net(method, seed):
    if seed not in SEEDS:
        raise ValueError("unknown fit")
    return restore(seed) if method == "vote" else get(method, seed)


def position(V, A, rough, seed, mode, obs=None):
    if mode == "fixed":
        return rough, "fixed"
    if mode not in ("gradient", "neural"):
        raise ValueError(mode)
    im, ok = radial_sections(V, A, rough) if obs is None else obs
    if im is None:
        return rough, "review"
    fit = single(
        observe(im, None if mode == "gradient" else net("vote", seed)), ok, True
    )
    step, action = constrained(fit, None, rough, A, ok, False)
    return (transform(rough, step) if action == "apply" else rough), action


def prepare(V, A, rough):
    dr, dz, r, grid = chart(rough, A)
    try:
        img = sample_volume(V, A, grid)
    except ValueError:
        return None
    if img.std((1, 2)).min() < 1e-5 or r.max() > 47:
        return None
    return r.astype("f"), img, grid[2]


@torch.no_grad()
def batch(items, seed, method="paired"):
    if method not in ("paired", "stack"):
        raise ValueError("unknown model")
    results = [None] * len(items)
    good = [j for j, t in enumerate(items) if t is not None]
    for start in range(0, len(good), 24):
        ids = good[start : start + 24]
        radius, images, xyz = map(np.stack, zip(*(items[j] for j in ids)))
        x = encode(
            torch.from_numpy(radius),
            torch.full_like(torch.from_numpy(radius), 2.5),
            torch.from_numpy(images),
        )
        u = score(method, net(method, seed), x)
        pred = decode(u, 0.5).numpy()
        for i, j in enumerate(ids):
            results[j] = xyz[i, np.arange(64), pred[i]]
    return results
