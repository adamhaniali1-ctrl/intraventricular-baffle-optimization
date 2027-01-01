"""Conditional model variation. Sampling enforces the same cyclic potential as MAP."""

import numpy as np, torch
from engine import encode, score, net
from ring import marginals, decode


def sample_ring(u, lam, n=128, seed=121):
    u = np.asarray(u, dtype=np.float64)
    a, k = u.shape
    if (
        a < 3
        or k < 2
        or not np.isfinite(u).all()
        or not np.isfinite(lam)
        or lam < 0
        or n < 1
    ):
        raise ValueError("Invalid cyclic energy or sample count")
    e = np.exp(u - u.max(1, keepdims=True))
    t = np.exp(-lam * (np.arange(k)[:, None] - np.arange(k)) ** 2)
    # B[i,r,s] covers all future terms, closing at s, given current r.
    b = np.empty((a, k, k))
    b[-1] = t
    for i in range(a - 2, -1, -1):
        z = np.einsum("ij,jk->ik", t, e[i + 1, :, None] * b[i + 1])
        if not np.isfinite(z).all() or not z.max() > 0:
            raise FloatingPointError("Suffix underflow")
        b[i] = z / z.max()
    rng = np.random.default_rng(seed)

    def draw(m):
        c = np.cumsum(m, axis=-1)
        if not (c[..., -1] > 0).all():
            raise FloatingPointError("Missing conditional mass")
        return (rng.random((n, 1)) * c[..., -1:] >= c).sum(-1).clip(max=k - 1)

    x = np.empty((n, a), int)
    x[:, 0] = draw(e[0] * b[0].diagonal())
    for i in range(1, a):
        x[:, i] = draw(t[x[:, i - 1]] * e[i] * b[i].T[x[:, 0]])
    return x


def describe(data, loop):
    r, img, xyz = data
    t = torch.from_numpy(r[None])
    x = encode(t, torch.full_like(t, 2.5), torch.from_numpy(img[None]))
    u = score("paired", net("paired", 12), x)
    lam = 0.5
    idx = np.arange(len(r))
    path = decode(u, lam)[0].numpy()
    if not np.allclose(xyz[idx, path], loop):
        raise ValueError("MAP mismatch")
    probs = marginals(u, lam)[0].numpy()
    cdf = probs.cumsum(1)
    dr = float(np.linalg.norm(xyz[0, 1] - xyz[0, 0]))
    bounds = np.stack([(cdf < p).sum(1) * dr for p in (0.05, 0.95)], 1)
    draws = sample_ring(u[0].numpy(), lam, n=16)
    return dict(
        calibrated=False,
        conditional_on_fixed_center_and_plane=True,
        center_ras_mm=xyz[0, 0].tolist(),
        direction_vectors=((xyz[:, 1] - xyz[:, 0]) / dr).tolist(),
        radius_p05_p95_mm=bounds.tolist(),
        alternative_loops_ras_mm=xyz[idx, draws].tolist(),
    )
