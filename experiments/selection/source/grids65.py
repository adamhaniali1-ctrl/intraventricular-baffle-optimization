"""Recheck a fixed patch after smoothing and on independent world-space grids."""

from search import *
from surface import *
from flatten import unfold
import csv, hashlib
from scipy.ndimage import label
from scipy.spatial.transform import Rotation

grids = [(0.5, 0), (0.5, 23), (0.25, 0), (0.25, 23), (0.25, -31)]


def grid(v, step, angle, D=4):
    # Fixed physical volume rotated relative to scanner axes. Clip back to the chart.
    R = Rotation.from_euler("zy", [angle, angle * 0.61], degrees=True).as_matrix()
    a = (
        np.array(np.meshgrid([0, 14], [0, 14], [v[:, 2].min(), v[:, 2].max() + 6]))
        .reshape(3, -1)
        .T
    )
    b = (a - [7, 7, 3]) @ R.T
    lo = np.floor(b.min(0) / step)
    hi = np.ceil(b.max(0) / step)
    shape = tuple((hi - lo).astype(int))
    pts = np.einsum(
        "ij,jk->ik", (np.indices(shape).reshape(3, -1).T + lo + 0.5) * step, R
    ) + [7, 7, 3]
    assert np.isfinite(pts).all()
    ids = np.flatnonzero(((pts[:, :2] >= 0) & (pts[:, :2] < 14)).all(1))
    x, y, z = pts[ids].T
    z = z - sample(v[:, 2], x, y, D)
    ok = (z >= 0) & (z < 6)
    return shape, ids[ok], x[ok], y[ok], z[ok]


def routes(g, h, D=4):
    shape, ids, x, y, z = g
    A = z < sample(h, x, y, D)

    def components(a):
        m = np.zeros(shape, dtype=bool)
        m.flat[ids] = a
        c, num = label(m)
        size = np.bincount(c.ravel())[1:]
        return (
            c.ravel()[ids],
            num,
            int(size.sum() - size.max(initial=0)),
            int(size.sum()),
        )

    a, na, oa, sa = components(A)
    b, nb, ob, sb = components(~A)

    def joined(c, s, t):
        return bool(np.intersect1d(c[s & (c > 0)], c[t & (c > 0)]).size)

    def port(i, j):
        return (abs(x - i) < 1.5) & (abs(y - j) < 1.5) & (z < 0.65)

    return (
        [joined(a, port(3, 7 + d), port(11, 7)) for d in [-1, 0, 1]]
        + [joined(b, y < 0.65, y > 13.35)],
        na,
        nb,
        oa,
        sa,
        ob,
        sb,
    )
