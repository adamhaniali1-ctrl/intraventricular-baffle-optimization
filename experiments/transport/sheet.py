"""Necessary local angle test for a one-piece piecewise-affine flat pattern. Artificial coordinates."""

import numpy as np

T = np.linspace(0, 1, 9)


def arch(l, r, h):
    # Floor x coordinates 0 and 14 have zero height. Side seam runs along edges.
    return np.stack([l - 0.5 + (r + 1 - l) * T, 4 * h * T * (1 - T)], axis=1)


def sample(l, r, h):
    a = arch(l, r, h)
    z = np.interp(np.arange(15), a[:, 0], a[:, 1], left=0, right=0)
    return np.maximum(0, np.ceil(z - 0.5 - 1.0e-10)).astype(int)


def vertices(strips, chart=None, station=1):
    # strips: batch,3,3 (left,right,height) in successive rows
    L, R, H = np.moveaxis(np.asarray(strips, float), -1, 0)
    y = L[..., None] - 0.5 + (R - L + 1)[..., None] * T
    z = H[..., None] * 4 * T * (1 - T)
    x = np.broadcast_to(np.arange(3)[None, :, None], z.shape)
    if chart is not None:
        x = x + np.asarray(station).reshape(-1, 1, 1) - 1
        z = z + chart(x, y)
    return np.stack([x, y, z], axis=-1)


def fan(p, flip=False):
    if flip:
        p = p[:, :, ::-1, :]
    v = np.stack(
        [
            p[:, 1, 2:],
            p[:, 2, 2:],
            p[:, 2, 1:-1],
            p[:, 1, :-2],
            p[:, 0, :-2],
            p[:, 0, 1:-1],
        ],
        axis=2,
    )
    a = v - p[:, 1, 1:-1, None, :]
    b = np.roll(a, -1, axis=2)
    theta = np.arctan2(np.linalg.norm(np.cross(a, b), axis=-1), (a * b).sum(-1))
    assert theta.min() > 0 and theta.max() < np.pi
    return np.tan(theta / 2)


def mismatch(tan, K):
    return np.maximum(
        (2 * np.arctan(tan / K)).sum(-1) - 2 * np.pi,
        2 * np.pi - (2 * np.arctan(tan * K)).sum(-1),
    ).max(-1)


def bounds(tan):
    lo = np.ones((len(tan), 1, 1))
    hi = lo * 10.0
    assert np.all(mismatch(tan, hi) <= 0)
    for _ in range(34):
        mid = (lo + hi) / 2
        ok = (mismatch(tan, mid) <= 0)[:, None, None]
        lo = np.where(ok, lo, mid)
        hi = np.where(ok, mid, hi)
    return hi.ravel()


def lower_bound(triples, flip=False, chart=None, station=1):
    return bounds(fan(vertices(triples, chart, station), flip))


def tests():
    # A flat patch, a folded extrusion (no intrinsic stretch), a peaked vertex.
    p = vertices([[[4, 10, 0]] * 3, [[4, 10, 2]] * 3, [[4, 10, 0]] * 3])
    p[-1, 1, 4, -1] = 1
    for flip in [False, True]:
        b = bounds(fan(p, flip))
        assert np.allclose(b[:2], 1) and b[-1] > 1.05
        print("plane, folded extrusion, peak", b.round(4))


if __name__ == "__main__":
    tests()
