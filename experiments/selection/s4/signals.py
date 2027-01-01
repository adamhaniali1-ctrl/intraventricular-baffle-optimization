"""Stage 4. Reduced resistor graphs and a derivative for paired clearance edits."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import connected_components
from geometry import get_maps, load_geometry, encode, batch, x, y


def solve(h, src):
    # Energy and normalized nodal half-edge energy for a unit-throughput resistor graph.
    keep = h > 1.0e-9
    if np.any(src[~keep] != 0):
        raise ValueError("blocked port")
    nodes = np.full(h.shape, -1, dtype=int)
    n = keep.sum()
    nodes[keep] = np.arange(n)
    a = np.r_[nodes[:-1, :].ravel(), nodes[:, :-1].ravel()]
    b = np.r_[nodes[1:, :].ravel(), nodes[:, 1:].ravel()]
    ok = (a >= 0) & (b >= 0)
    a, b = a[ok], b[ok]
    s = src[keep]
    if n < 2 or abs(s.sum()) > 1.0e-10 or s.max() <= 0:
        raise ValueError("invalid forcing")
    r = h[keep] ** -3
    c = 2 / (r[a] + r[b])
    L = coo_matrix(
        (np.r_[c, c, -c, -c], (np.r_[a, b, a, b], np.r_[a, b, b, a])), shape=(n, n)
    ).tocsr()
    if connected_components(L, directed=False, return_labels=False) != 1:
        raise ValueError("disconnected graph")
    pivot = s.argmin()
    mask = np.arange(n) != pivot
    p = np.zeros(n)
    p[mask] = spsolve(L[mask, :][:, mask], s[mask])
    if np.max(np.abs(L @ p - s)) > 1e-7:
        raise ArithmeticError("mass balance")
    flux = c * (p[a] - p[b])
    e = 0.5 * r * np.bincount(np.r_[a, b], np.tile(flux**2, 2), minlength=n)
    R = e.sum()
    if not np.isclose(R, (s * p).sum(), atol=1e-10, rtol=1e-7):
        raise ArithmeticError("energy identity")
    z = np.zeros_like(h)
    z[keep] = e / R
    return R, z


def setup(w, h, inlet):
    def half(a):
        return a.reshape(56, 2, 56, 2).mean((1, 3))

    h = half(h)
    port = half(inlet)
    target = half((abs(x - 11) < 1.5) & (abs(y - 7) < 1.5))
    a = port / port.sum() - target / target.sum()
    b = np.zeros_like(a)
    b[:, 0] = 1 / 56
    b[:, -1] = -1 / 56
    return h, a, b


def fields(h, a, b):
    R, A = solve(h, a)
    S, B = solve(6.0 - h, b)
    # Local log-odds change s transfers free height from B to A. Derivatives
    # of log R_A and log R_B are respectively -3*A*(1-f) and +3*B*f.
    f = h / 6
    return np.log([R, S]), np.stack([A, B, A * (1 - f), B * f])


def pool(F):
    return F.reshape(4, 28, 2, 28, 2).sum((2, 4))


def cache():
    import torch

    torch.set_num_threads(1)
    d = load_geometry()
    items = []
    signals = []
    maps = []
    for alt in (False, True):
        for i in range(len(d["ids"])):
            raw = get_maps(d, i, alt)
            items.append(encode(*raw))
            R, F = fields(*setup(*raw))
            signals.append(R)
            maps.append(pool(F))
    a, b, c, e = batch(items)
    np.savez_compressed(
        "graph.npz",
        x=a.numpy(),
        mask=b.numpy(),
        V=c.numpy(),
        old=e.numpy(),
        r=np.array(signals, dtype="f"),
        F=np.array(maps, dtype="f"),
        ids=d["ids"],
    )
    print("cached", len(items))


if __name__ == "__main__":
    cache()
