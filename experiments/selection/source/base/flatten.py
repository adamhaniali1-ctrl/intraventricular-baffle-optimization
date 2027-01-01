"""Global least-squares conformal trial. Its distortion is an achieved value, not an optimum."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def crosses(q):
    # Non-neighbor intersections, including collinear contact.
    a = q
    b = np.roll(q, -1, axis=0)
    lo = np.minimum(a, b)
    hi = np.maximum(a, b)
    i, j = np.where(
        np.triu(
            ((hi[:, None] >= lo[None] - 1e-10) & (lo[:, None] <= hi[None] + 1e-10)).all(
                2
            ),
            2,
        )
    )
    keep = j - i < len(q) - 1
    i = i[keep]
    j = j[keep]

    def side(p, r, s):
        d = r - p
        u = s - p
        return d[:, 0] * u[:, 1] - d[:, 1] * u[:, 0]

    def split(i, j):
        return side(a[i], b[i], a[j]) * side(a[i], b[i], b[j]) <= 1e-14

    return int(np.sum(split(i, j) & split(j, i)))


def unfold(v, f, seam):
    ids, local = np.unique(f.ravel(), return_inverse=True)
    local = local.reshape(f.shape)
    n = len(ids)
    a, b, c = v[f].transpose(1, 0, 2)
    u = b - a
    w = c - a
    L = np.linalg.norm(u, axis=1)
    x = (u * w).sum(1) / L
    y = np.linalg.norm(np.cross(u, w), axis=1) / L
    area2 = L * y
    gx = np.c_[-1 / L, 1 / L, 0 * L]
    gy = np.c_[(x / L - 1) / y, -x / L / y, 1 / y]
    # Discrete Cauchy-Riemann energy, weighted by face area.
    coeff = (
        np.vstack((np.c_[gx, -gy], np.c_[gy, gx])) * np.sqrt(np.tile(area2, 2))[:, None]
    )
    rows = np.repeat(np.arange(2 * len(f)), 6)
    cols = np.tile(np.c_[local, local + n], (2, 1)).ravel()
    M = coo_matrix((coeff.ravel(), (rows, cols)), shape=(2 * len(f), 2 * n)).tocsr()
    i, j = [np.argmin(np.linalg.norm(v[ids, :2] - [x, 7], axis=1)) for x in (0, 14)]
    lock = [i, j, i + n, j + n]
    free = np.setdiff1d(np.arange(2 * n), lock)
    ans = np.zeros(2 * n)
    ans[j] = 14
    A = M[:, free]
    ans[free] = spsolve((A.T @ A).tocsc(), -A.T @ (M @ ans))
    uv = ans.reshape(2, n).T
    J = np.stack(
        [uv[local].transpose(0, 2, 1) @ d[..., None] for d in [gx, gy]], axis=2
    )[..., 0]
    det = np.linalg.det(J)
    sing = np.linalg.svd(J, compute_uv=False)
    ratio = sing[:, 0] / sing[:, 1]
    pattern = np.zeros((len(v), 2))
    pattern[ids] = uv
    crossings = crosses(pattern[seam])
    # Choose a single global scale to minimize peak absolute log stretch.
    scale = (sing.min() * sing.max()) ** (-0.5)
    pattern *= scale
    nextids = np.roll(seam, -1)
    stretch = np.linalg.norm(pattern[seam] - pattern[nextids], axis=1) / np.linalg.norm(
        v[seam] - v[nextids], axis=1
    )
    return (
        dict(
            strain_proxy=float(np.sqrt(sing.max() / sing.min()) - 1),
            seam_distortion=float(max(abs(stretch - 1))),
            flips=int((det <= 1e-10).sum()),
            cross=crossings,
            Kmax=float(max(ratio)),
            K95=float(np.percentile(ratio, 95)),
            area=float(area2.sum() / 2),
        ),
        pattern,
        ratio,
    )
