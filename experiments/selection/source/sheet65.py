from probe65 import *
from scipy.sparse import vstack
from scipy.sparse.linalg import factorized


def grad(x, f, idx, n):
    a, b, c = x[f].transpose(1, 0, 2)
    u = b - a
    w = c - a
    L = np.linalg.norm(u, axis=1)
    p = (u * w).sum(1) / L
    q = np.linalg.norm(np.cross(u, w), axis=1) / L
    g = np.stack(
        [np.c_[-1 / L, 1 / L, 0 * L], np.c_[(p / L - 1) / q, -p / (q * L), 1 / q]], 1
    )
    return coo_matrix(
        (
            g.ravel(),
            (np.repeat(np.arange(2 * len(f)), 3), np.repeat(idx[f], 2, axis=0).ravel()),
        ),
        shape=(2 * len(f), n),
    ).tocsr()


def proj(M, target=1.077):
    # split each 2D map into a similarity (a,b) and an anti-similarity (c,d).
    J = M.reshape(-1, 4)
    a, b, c, d = (
        (J[:, 0] + J[:, 3]) / 2,
        (J[:, 1] - J[:, 2]) / 2,
        (J[:, 0] - J[:, 3]) / 2,
        (J[:, 1] + J[:, 2]) / 2,
    )
    R = np.hypot(a, b)
    S = np.hypot(c, d)
    gap = R - S
    K = (R + S) / np.maximum(gap, 1e-12)
    rho = (target - 1) / (target + 1)
    A = R + rho * np.maximum(0, S - rho * R) / (1 + rho * rho)
    B = np.minimum(S, rho * A)
    A = A.clip(1 / 1.345 + B, 1.345 - B)
    r = A / np.maximum(R, 1e-16)
    s = B / np.maximum(S, 1e-16)
    q, w, e, t = a * r, b * r, c * s, d * s
    return (
        np.stack([q + e, w + t, t - w, q - e], axis=1).reshape(-1, 2),
        K.max(),
        gap.min(),
        (R + S).max(),
    )


def common(shapes, f, r, steps=120, fixed=None, verbose=False):
    # Share *all* material boundary coordinates. Interior mesh points are chart samples.
    ids = np.unique(f)
    interior = np.setdiff1d(ids, r)
    m = len(r)
    l = len(interior)
    n = m + len(shapes) * l
    maps = []
    mat = []
    uvs = []
    u = np.zeros((n, 2))
    for i, x in enumerate(shapes):
        idx = np.zeros(len(x), int)
        idx[r] = np.arange(m)
        idx[interior] = m + i * l + np.arange(l)
        maps.append(idx)
        mat.append(grad(x, f, idx, n))
        _, uv, _ = unfold(x, f, r)
        u[idx[interior]] = uv[interior]
        u[:m] += uv[r] / len(shapes)
        uvs.append(uv)
    G = vstack(mat).tocsr()
    if fixed is not None:
        u[:m] = fixed
    # Seed by extending each boundary displacement harmonically.
    active = m if fixed is not None else 1
    F = G[:, active:]
    solver = factorized((F.T @ F).tocsc())
    G0 = G[:, :active] @ u[:active]
    H = np.vstack(
        [
            a @ np.vstack([v[r], np.tile(v[interior], (len(shapes), 1))])
            for a, v in zip(mat, uvs)
        ]
    )
    u[active:] = solver(F.T @ (H - G0))
    W = G @ u
    dual = np.zeros_like(W)
    best = np.inf
    for it in range(steps):
        obj = proj(W)
        _, k, lo, hi = obj
        ratio = max(k / 1.08, 1 / (1.35 * max(lo, 1e-12)), hi / 1.35)
        if ratio < best:
            best = ratio
            res = u.copy()
            metrics = (it, k, lo, hi)
        if verbose and it in (0, 5, 10, 20, 40, 80, 119, 199, 299):
            print(it, round(k, 4), round(lo, 4), round(hi, 4))
        if ratio < 0.99995:
            break
        T = proj(W + dual)[0] if it else obj[0]
        u[active:] = solver(F.T @ (T - dual - G0))
        W = G @ u
        dual += W - T
    return [res[ii] for ii in maps], metrics


if __name__ == "__main__":
    import time

    for k, j in [("000", "B3"), ("025", "C103"), ("034", "C024"), ("035", "C092")]:
        st = time.time()
        x, y, f, r, z, d = adapt(k, j)
        U, metrics = common([x, y], f, r, verbose=True)
        print(k, metrics, round(time.time() - st, 2), flush=True)
