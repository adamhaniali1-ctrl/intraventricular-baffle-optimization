from itertools import product
from audit65 import *
from scipy.ndimage import map_coordinates
from base.surface import edges


def trial_paths(k, reserve=False):
    # Tightly sorted alternatives for each rail. Cost controls only sampling.
    from itertools import product

    tile = np.load("tiles/" + k + ".npz")
    heights = np.stack([tile["w"], tile["raw"]])

    def penalty(x, y):
        u = [z[x, y] for z in heights]
        L = np.hypot(np.diff(x), np.diff(y)) / 8
        a, b = [np.diff(v) / L for v in u]
        slope = abs(b - a)
        return float(np.sum((slope**4 + abs(np.arctan(a) - np.arctan(b)) ** 4) * L))

    X = np.arange(113)
    low = []
    for p, d, e in product(range(20, 27, 2), range(36, 41, 2), range(18, 41, 2)):
        if d - p > 16:
            continue
        y = np.minimum(d, np.maximum(p, d - np.maximum(0, 48 - X)))
        y[X > 64] = (
            np.maximum(e, d - X[X > 64] + 64)
            if e <= d
            else np.minimum(e, d + X[X > 64] - 64)
        )
        if y[84:101].max() >= 44:
            continue
        low.append((penalty(X[4:105], y[4:105]), y))
    high = []
    for q, r, start in product(range(86, 103, 2), range(72, 103, 2), [36, 48, 64]):
        if abs(q - r) > 40:
            continue
        y = q + np.sign(r - q) * np.clip(X - start, 0, abs(r - q))
        if y[84:101].min() <= 68:
            continue
        high.append((penalty(X[4:105], y[4:105]), y))
    if reserve:
        low = [(a, l) for a, l in low if l[36] < 28 and max(l) <= 38]
        high = [(a, r) for a, r in high if r[40:73].min() >= 96]

    def keep(A):
        seen = set()
        items = []
        for score, y in sorted(A, key=lambda a: a[0]):
            if y.tobytes() not in seen:
                items.append((score, y))
                seen.add(y.tobytes())
        return items[:14]

    left = keep(low)
    right = keep(high)
    out = []
    for (a, l), (b, r) in product(left, right):

        def ends(indices):
            costs = []
            for t in indices:
                Y = np.arange(l[t], r[t] + 1)
                j = X[t:5] if t < 10 else X[104 : t + 1]
                if t < 10 and t > 4:
                    j = X[4 : t + 1]
                costs.append(
                    (
                        penalty(np.full_like(Y, t), Y)
                        + penalty(j, l[j])
                        + penalty(j, r[j]),
                        t,
                    )
                )
            return sorted(costs)

        for (c, i), (d, j) in product(
            ends([0, 2, 4])[:2], ends([104, 106, 108, 110, 112])[:2]
        ):
            # Avoid very narrow sections when approximating the target arch.
            if (r - l).min() < 36:
                continue
            out.append((a + b + c + d, i, j, l, r))
    out.sort(key=lambda t: t[0])
    keepers = []
    for a, i, j, l, r in out:
        if any(
            abs(i - I) + abs(j - J) + abs(l - L).mean() + abs(r - R).mean() < 2
            for _, I, J, L, R in keepers
        ):
            continue
        keepers.append((a, i, j, l, r))
        if len(keepers) == 12:
            break
    return keepers


def margin(p, q):
    _, i, j, l, r = p
    a = q
    d = np.roll(q, -1, axis=0) - a
    t = (np.arange(113)[None, :] / 8 - a[:, 0, None]) / np.where(
        abs(d[:, 0, None]) < 1e-14, np.inf, d[:, 0, None]
    )
    u, v = np.where((t > 0) & (t < 1))
    x, y, h = np.vstack([q, a[u] + t[u, v, None] * d[u]]).T
    return np.min(
        np.minimum.reduce(
            [
                x - i / 8,
                j / 8 - x,
                y - np.interp(x * 8, np.arange(113), l) / 8,
                np.interp(x * 8, np.arange(113), r) / 8 - y,
            ]
        )
        - abs(h)
    )


@lru_cache(None)
def railset(k):
    return trial_paths(k) + trial_paths(k, True)


def design(k, n, source, D=4, hfactor=1.0, taper=1):
    _, i, j, l, r = railset(k)[n]
    v, t = wall(field(k), D)
    w2 = wall(field(np.load("tiles/" + k + ".npz")["raw"]), D)[0]
    x, y = v[:, :2].T

    def rails(x):
        return (
            np.interp(x * 8, np.arange(113), l) / 8,
            np.interp(x * 8, np.arange(113), r) / 8,
        )

    bottom, top = rails(x)
    u = np.clip((y - bottom) / (top - bottom), 0, 1)
    ax = plans(k)[source][:, 2]
    h = np.interp(
        x, np.r_[i / 8, np.arange(1, 13), max(12.5, min(13, j / 8 - 0.5)), j / 8], ax
    )
    h *= np.clip((j / 8 - x) / 1.5, 0, 1) ** (taper - 1)
    z = 4 * hfactor * h * u * (1 - u)
    a, b = v[t, :2].mean(1).T
    A, B = rails(a)
    f = t[(a > i / 8) & (a < j / 8) & (b > A) & (b < B)]
    E, S = edges(f)
    assert abs(z[S]).max() < 1e-9
    ii = np.flatnonzero(z > 0)
    a, b = np.vstack([E, E[:, ::-1]]).T
    L = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(v), len(v))).tocsr()
    count = np.maximum(1, np.bincount(a, minlength=len(v)))
    for _ in range(D * D // 4):
        z[ii] = 0.5 * z[ii] + 0.5 * (L @ z)[ii] / count[ii]
    certify(v, f, S, z)
    support_change = w2[:, 2] - v[:, 2]
    K = (
        coo_matrix(
            (count, (np.arange(len(v)), np.arange(len(v)))), shape=L.shape
        ).tocsr()
        - L
    )
    disp = support_change.copy()
    disp[ii] = spsolve(K[ii, :][:, ii], -K[ii, :][:, S] @ disp[S])
    disp[ii] = np.maximum(disp[ii], support_change[ii] - 0.85 * z[ii])
    x = v.copy()
    x[:, 2] += z
    y = x.copy()
    y[:, 2] += disp
    return x, y, f, S, z, support_change


sources = dict(zip(studies, ["C034", "C103", "C024", "C092"]))


def trial(job):
    k, n = job
    src = sources[k]
    P = railset(k)[n]
    x, y, f, r, z, d = design(k, n, src)
    U, m = common([x, y], f, r, steps=28)
    q = np.maximum(*[metrics(X, u, f, r) for X, u in zip([x, y], U)])
    margin0 = min(margin(P, s) for s in mapped(k))
    return dict(
        key=k,
        n=n,
        src=src,
        cost=P[0],
        first=P[1],
        last=P[2],
        minmargin=margin0,
        K=q[0],
        scale=q[1],
        edge=q[2],
        ok=check(q),
    )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        a = list(ex.map(trial, product(studies, range(12))))
        csvwrite("trial65.csv", a)
    for k in studies:
        print(k, [(r["n"], round(r["K"], 3), r["ok"]) for r in a if r["key"] == k])
