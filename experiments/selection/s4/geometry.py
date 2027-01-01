"""Geometry-only input adapter for the fixed Stage 1 benchmark."""

from pathlib import Path
import numpy as np
import torch

N = 112
S = 28
K = N // S
HEIGHT = 6.0
x, y = (np.indices((N, N)) + 0.5) / 8


def inside(a, b, p):
    z = np.zeros_like(a, dtype=bool)
    for (u, v), (s, t) in zip(p, np.roll(p, -1, axis=0)):
        if t != v:
            z ^= ((v > b) != (t > b)) & (a < u + (b - v) * (s - u) / (t - v))
    return z


def load_geometry(path="source/S1_geometry.npz"):
    with np.load(Path(path), allow_pickle=False) as f:
        d = dict(f)
    assert np.allclose(d["xy"][-N * N :], np.stack([x, y], axis=-1).reshape(-1, 2))
    return d


def get_maps(data, i, alt=False):
    key = data["ids"][i].split("|")[0]
    wall = data[("wall_alt_" if alt else "wall_") + key]
    gap = data["gap_alt" if alt else "gap"][i]
    H = lambda z: z[-N * N :].reshape(N, N)
    return H(wall), H(gap), inside(x, y, data["inlet_" + key][:, :2])


def section(gap, mid, entry, exit):
    # First index is the ordered route axis. Second runs across that route.
    def block(z):
        return z.reshape(S, K, N)

    def avg(z):
        return block(z).mean((1, 2))

    def peak(z):
        return block(z).max((1, 2))

    width = avg(gap)

    def wavg(z):
        return avg(gap * z) / np.maximum(width, 1e-12)

    live = width > 1e-10
    center = wavg(y)
    z = wavg(mid)
    m0 = np.sum(width * z) / width.sum()
    values = [
        width / HEIGHT,
        peak(gap) / HEIGHT,
        avg(gap > 1e-10),
        (center - 7) / 7,
        np.sqrt(wavg((y - center.repeat(K)[:, None]) ** 2)) / 7,
        (z - m0) / HEIGHT,
        np.sqrt(wavg((mid - z.repeat(K)[:, None]) ** 2)) / HEIGHT,
        avg(entry),
        avg(exit),
        np.linspace(-1 + 1 / S, 1 - 1 / S, S),
    ]
    # Eight transverse bins keep left/right information, including margins.
    profile = gap.reshape(S, K, 8, N // 8).mean((1, 3)) / HEIGHT
    feat = np.column_stack(values + [profile])
    feat[~live] = 0
    return feat, live


def encode(wall, h, inlet):
    if (
        any(a.shape != (N, N) for a in (wall, h, inlet))
        or not np.isfinite(h).all()
        or not np.isfinite(wall).all()
    ):
        raise ValueError("bad input map")
    if h.min() < -1e-9 or h.max() >= HEIGHT:
        raise ValueError("invalid gap")
    h = np.maximum(h, 0)
    target = (abs(x - 11) < 1.5) & (abs(y - 7) < 1.5)
    if not inlet.any() or (inlet & target).any() or h[inlet | target].min() <= 0:
        raise ValueError("openings must be covered and separate")
    a, ma = section(h, wall + h / 2, inlet, target)
    b, mb = section((HEIGHT - h).T, (wall + (HEIGHT + h) / 2).T, x < 0.5, x > 13.5)
    ids = np.flatnonzero(ma)
    if not ma[ids[0] : ids[-1] + 1].all():
        raise ValueError("interrupted tunnel")
    # [i,j] equals the tunnel volume below the patch in A strip i and B strip j
    # via midpoint quadrature. B has the complementary volume in each tile.
    V = h.reshape(S, K, S, K).sum((1, 3)) / 64
    q = inlet.sum(1) / inlet.sum() - target.sum(1) / target.sum()
    weight = (np.cumsum(q) - q * 0.5) ** 2
    ra = np.sum(weight / np.maximum((h**3).sum(1), 1e-10))
    room = (HEIGHT - h).sum(0).min() / 8
    if not (ra > 0 and room > 0):
        raise ValueError("no open passage")
    return np.stack([a, b]), np.stack([ma, mb]), V, np.log([ra, 84 / room])


def batch(items):
    return tuple(
        torch.as_tensor(np.stack(z), dtype=torch.bool if i == 1 else torch.float32)
        for i, z in enumerate(zip(*items))
    )
