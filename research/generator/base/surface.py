"""Fixed PL support. The seams follow existing support edges including both diagonals."""

import numpy as np
from scipy.sparse import coo_matrix


def wall(chart, D=4):
    n = 14 * D
    a = np.arange((n + 1) ** 2).reshape(n + 1, n + 1)
    b = np.arange(n * n).reshape(n, n) + a.size
    x, y = np.indices(a.shape).reshape(2, -1) / D
    i, j = (np.indices(b.shape).reshape(2, -1) + 0.5) / D
    x = np.r_[x, i]
    y = np.r_[y, j]
    v = np.c_[x, y, chart(x, y)]
    q = np.stack([a[:-1, :-1], a[1:, :-1], a[1:, 1:], a[:-1, 1:]], axis=2)
    t = np.stack([q, np.roll(q, -1, 2), np.broadcast_to(b[..., None], q.shape)], axis=3)
    return v, t.reshape(-1, 3)


def sample(z, x, y, D=4):
    # Exact barycentric evaluation on the 4 triangles of each cell.
    n = 14 * D
    i = np.minimum((D * x).astype(int), n - 1)
    j = np.minimum((D * y).astype(int), n - 1)
    u = D * x - i
    v = D * y - j
    o = i * (n + 1) + j
    return (
        z[o] * np.maximum(0, 1 - u - v)
        + z[o + n + 1] * np.maximum(0, u - v)
        + z[o + n + 2] * np.maximum(0, u + v - 1)
        + z[o + 1] * np.maximum(0, v - u)
        + z[(n + 1) ** 2 + n * i + j] * 2 * np.minimum.reduce((u, v, 1 - u, 1 - v))
    )


def extents(s, x):
    l, r, h = [np.interp(x, np.arange(15), v) for v in np.asarray(s).T]
    return l - 0.5, r + 0.5, h


def edges(faces):
    e = np.concatenate([faces[:, [k, (k + 1) % 3]] for k in range(3)])
    unique, idx, count = np.unique(
        np.sort(e, 1), return_index=True, return_counts=True, axis=0
    )
    assert count.max() == 2
    rim = e[idx[count == 1]]
    nxt = dict(rim.tolist())
    assert len(nxt) == len(rim)
    loop = [min(nxt)]
    while nxt[loop[-1]] != loop[0]:
        loop.append(nxt[loop[-1]])
        assert len(loop) <= len(rim)
    assert (
        len(loop) == len(rim) and len(np.unique(faces)) - len(unique) + len(faces) == 1
    )
    return unique, np.array(loop)


def lift(v, t, s, passes=4):
    x, y = v[:, :2].T
    l, r, h = extents(s, x)
    u = np.clip((y - l) / (r - l), 0, 1)
    z = 4 * h * u * (1 - u)
    cx, cy = v[t, :2].mean(1).T
    left, right, _ = extents(s, cx)
    f = t[(cy > left) & (cy < right)]
    assert ((y[f] >= l[f]) & (y[f] <= r[f])).all()
    e, seam = edges(f)
    assert np.max(abs(z[seam])) < 1e-10
    interior = np.flatnonzero(z > 0)
    assert np.array_equal(np.union1d(interior, seam), np.unique(f))
    a, b = np.concatenate([e, e[:, ::-1]]).T
    adj = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(v),) * 2).tocsr()
    count = np.bincount(a, minlength=len(v))
    for _ in range(passes):
        z[interior] = 0.5 * z[interior] + 0.5 * (adj @ z)[interior] / count[interior]
    return f, seam, z


def certify(v, f, seam, z):
    # Footprint is a subcomplex of a fixed, embedded, non-overlapping planar grid.
    # Positive projected area, shared edges and a single height per node preclude crossing.
    p = v[f, :2]
    d = p[:, 1] - p[:, 0]
    b = p[:, 2] - p[:, 0]
    assert np.all(d[:, 0] * b[:, 1] - d[:, 1] * b[:, 0] > 0)
    e, loop = edges(f)
    assert np.array_equal(seam, loop)
    assert np.all(z[loop] == 0) and np.all(z[np.setdiff1d(f, loop)] > 0)
    assert np.all(z[f].max(1) > 0) and np.count_nonzero(z[e].max(1) == 0) == len(loop)
    assert np.max(z) < 6
    # Guard spans [6,8] x [0,4.25]. Polygon is x-monotone with integer x knots.
    x, y = v[loop, :2].T
    assert y[(x >= 6) & (x <= 8)].min() > 4.25


def covers(v, z, offset):
    # Exact for square port edges on the grid lines and a PL height.
    x, y = v[:, :2].T
    return all(
        np.min(z[(abs(x - a) <= 1.5) & (abs(y - b) <= 1.5)]) > 0
        for a, b in [(3, 7 + offset), (11, 7)]
    )
