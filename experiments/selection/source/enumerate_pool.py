from summary65 import *
from scipy.spatial.distance import pdist, squareform
from scipy.sparse import diags, eye
from base.surface import edges
from base.surface import covers
import time

valid_keys = [k for k in studies if preflight(k).min() > 0]


def batch_shapes(k, n, names, D=4):
    # Batch the identical interpolation and smoothing used by routes65.design.
    p = railset(k)[n]
    _, i, j, l, r = p
    m, t, amp = config(k)
    A, B, f, seam, z, d = design(k, n, names[0], D, amp, t)
    v = A.copy()
    v[:, 2] -= z
    X, Y = v[:, :2].T
    lo, hi = [np.interp(X * 8, np.arange(113), rail) / 8 for rail in (l, r)]
    U = np.clip((Y - lo) / (hi - lo), 0, 1)
    stations = np.r_[i / 8, np.arange(1, 13), max(12.5, min(13, j / 8 - 0.5)), j / 8]
    H = 4 * amp * U * (1 - U) * np.clip((j / 8 - X) / 1.5, 0, 1) ** (t - 1)
    xs, idx = np.unique(X, return_inverse=True)
    g = np.stack(
        [np.interp(xs, stations, plans(k)[name][:, 2]) for name in names], axis=1
    )
    Z = H[:, None] * g[idx]
    E, _ = edges(f)
    a, b = np.vstack([E, E[:, ::-1]]).T
    L = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(v), len(v))).tocsr()
    count = np.maximum(1, np.bincount(a, minlength=len(v)))
    P = diags(0.5 * (z > 0)) @ (eye(len(v)) + diags(1 / count) @ L)
    for _ in range(D * D // 4):
        Z = P @ Z
    assert np.allclose(Z[:, 0], z, atol=1e-10)
    # The height displacement is the harmonic extension from the fixed boundary.
    ii = np.flatnonzero(z > 0)
    K = diags(count).tocsr() - L
    disp = d.copy()
    disp[ii] = spsolve(K[ii, :][:, ii], -K[ii, :][:, seam] @ disp[seam])
    Zraw = np.maximum(Z + (disp - d)[:, None], 0.15 * Z)
    Zraw[z == 0] = 0
    assert np.allclose(Zraw[:, 0], z + B[:, 2] - A[:, 2] - d, atol=1e-10)
    # Exact Stage 6.5 area gates at both endpoints, linear for intermediate walls.
    ix, jy = (np.indices((112, 112)) + 0.5) / 8

    def gaps(h):
        # At 4 subdivisions per unit, sample at the original 8 x grid density.
        x = ix.ravel()
        y = jy.ravel()
        I = (x * D).astype(int)
        J = (y * D).astype(int)
        o = (I + (x * D - I > 0.5)) * (14 * D + 1) + J + (y * D - J > 0.5)
        c = (14 * D + 1) ** 2 + 14 * D * I + J
        return (0.5 * (h[o] + h[c])).reshape(112, 112, -1)

    g0, g1 = map(gaps, (Z, Zraw))
    assert np.allclose(g0[:, :, 0], sample(z, ix, jy))

    def area(g):
        return g.sum(1)[40:72].min(0) / 8, 84 - g.sum(0).max(0) / 8

    u, v0 = area(g0)
    u1, v1 = area(g1)
    # Cheap resistance proxy using primary polygon and uniform port loading.
    inlet = inside(ix, jy, mapped(k)[0]).sum(1)
    q = inlet / inlet.sum() - (abs(ix[:, 0] - 11) < 1.5) / 24
    frac = (np.cumsum(q) - q / 2) ** 2

    def proxy(g):
        return np.sum(frac[:, None] / np.maximum((g**3).sum(1), 1.0e-10), axis=0)

    resistance = np.maximum(proxy(g0), proxy(g1))
    support = all(covers(v, z, d) for d in range(-2, 3))
    clearance = min(margin(p, t) for t in mapped(k))
    info = []
    for h, name in enumerate(names):
        mina = min(u[h], u1[h])
        minb = min(v0[h], v1[h])
        info.append(
            dict(
                key=k,
                source=name,
                rail=n,
                amplitude=amp,
                taper=t,
                areaA=mina,
                areaB=minb,
                proxyA=resistance[h],
                volume=Z[:, h].sum() / (2 * D**2),
                margin=clearance,
                coverage=support,
                allowed=bool(
                    support
                    and clearance > 0
                    and mina >= 9
                    and minb >= 42
                    and Z[:, h].max() < 6
                    and Zraw[:, h].max() < 6
                ),
            )
        )
    # Piecewise linear mass-lumped volume integration.
    weights = np.bincount(wall(field(k), D)[1].ravel(), minlength=len(X)) / (12 * D * D)
    return info, (Z * weights[:, None]).T


def distances(Z):
    Z = Z[:, Z.max(0) > 0]
    v = Z.sum(1)
    D = squareform(pdist(Z, "cityblock"))
    return 2 * D / (v[:, None] + v[None, :] + D)


def far(D, seed):
    seq = [seed]
    d = D[seed].copy()
    for _ in range(len(d) - 1):
        d[seq[-1]] = -1
        i = np.argmax(d)
        seq.append(int(i))
        d = np.minimum(d, D[i])
    return np.array(seq)


def get_pool(k):
    prev = qualified(read("cases/" + k + "/audit.csv"))
    names = list({tuple(plans(k)[r["id"]][:, 2]): r["id"] for r in prev}.values())
    early = rows("accepted65")
    names0 = [a["source"] for a in early if a["key"] == k and a["screen"] == "True"]
    configs = config(k)
    entries = []
    heights = []
    for n in range(len(railset(k))):
        data, Z = batch_shapes(k, n, names)
        entries.extend(data)
        heights.append(Z)
    Z = np.vstack(heights)
    assert np.isfinite(Z).all()
    csvwrite(k + "-all.csv", entries)
    filtered = np.array([i for i, a in enumerate(entries) if a["allowed"]])
    _, unique = np.unique(Z[filtered].round(12), axis=0, return_index=True)
    idx = filtered[np.sort(unique)]
    pool = [entries[i] for i in idx]
    for i, a in enumerate(pool):
        a.update(idx=i)
    X = Z[idx]
    np.save(k + "-vectors.npy", X)
    csvwrite(k + "-pool.csv", pool)
    print(
        "enumerated", k, len(names), len(entries), len(filtered), len(idx), flush=True
    )
    D = distances(X)
    np.save(k + "-D.npy", D.astype("f"))
    seq = far(D, np.argmin([r["proxyA"] for r in pool]))
    np.save(k + "-seq.npy", seq)
    return k


if __name__ == "__main__":
    for k in valid_keys:
        get_pool(k)
