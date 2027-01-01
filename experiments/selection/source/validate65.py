from run65 import *
from base.surface import covers
from grids65 import grid, routes, grids

betas = np.array([0, 0.10, 0.25, 0.5, 0.75, 1])


def bound(k):
    z = preflight(k)
    for i, w in enumerate(z):
        if w <= 0:
            assert all(margin(p, mapped(k)[i]) <= w + 1e-6 for p in railset(k))
    return np.min(z)


def assess(k, D):
    n, t, amp = config(k)
    p = railset(k)[n]
    src = sources[k]
    x, y, f, r, z, d = design(k, n, src, D, amp, t)
    shapes = [x + b * (y - x) for b in betas]
    U, m = common(shapes, f, r, steps=45)
    assert all(np.array_equal(u[r], U[0][r]) for u in U)
    raw_foot = wall(field(np.load("tiles/" + k + ".npz")["raw"]), D)[0]
    assert np.max(abs(raw_foot[r] - y[r])) < 1.0e-10
    margins0 = np.array([margin(p, q) for q in mapped(k)])
    W = np.array(
        [np.min([margin(p, q) for q in mapped(k, ang)]) for ang in range(0, 360, 45)]
    )
    ids = np.unique(f)
    np.savez_compressed(
        "fits/" + k + "-" + str(D) + ".npz",
        f=np.searchsorted(ids, f),
        ids=ids,
        r=np.searchsorted(ids, r),
        shape0=x[ids],
        shape1=y[ids],
        z=z[ids],
        delta=d[ids],
        maps=np.array(U)[:, ids],
        betas=betas,
        margin=margins0,
        angles=W,
    )
    i, j = (np.indices((112, 112)) + 0.5) / 8
    rows = []
    for b in sorted(set([*betas, 0.05, 0.175, 0.375, 0.625, 0.875])):
        u = min(np.searchsorted(betas, b, side="right"), len(betas) - 1)
        a = (b - betas[u - 1]) / (betas[u] - betas[u - 1])
        uv = U[u - 1] + a * (U[u] - U[u - 1])
        X = x + b * (y - x)
        vals = metrics(X, uv, f, r)
        g = z + b * (y[:, 2] - x[:, 2] - d)
        assert abs(g[z == 0]).max() < 1.0e-10
        g[z == 0] = 0
        certify(x, f, r, g)
        support = x.copy()
        support[:, 2] = x[:, 2] - z + b * d
        assert np.max(abs(X[r] - support[r])) < 1e-9
        assert all(covers(support, g, v) for v in range(-2, 3))
        gap = sample(g, i, j, D)
        A = gap.sum(1)[40:72].min() / 8
        B = ((6 - gap).sum(0) / 8).min()
        conn = None
        if b in (0, 1):
            conn = all(all(routes(grid(support, *par, D), g, D)[0]) for par in grids)
        rows.append(
            dict(
                key=k,
                D=D,
                n=n,
                source=src,
                taper=t,
                amplitude=amp,
                wall=b,
                interpolated=b not in betas,
                K=vals[0],
                scale=vals[1],
                edge=vals[2],
                flips_or_cross=int(vals[3]),
                areaA=A,
                areaB=B,
                connected=conn,
                min_rim=margins0.min(),
                box=bound(k) if b == 0 else None,
                orientations=sum(W > 0),
                pattern_pass=check(vals),
                geometry_pass=bool(
                    check(vals) and A >= 9 and B >= 42 and conn != False
                ),
            )
        )
    # Alternate assumed motion: impose direct vertical translation throughout.
    # Analyse both a frozen material correspondence and a new registration into the SAME pattern.
    rigid = x.copy()
    rigid[:, 2] += d
    V, _ = common([rigid], f, r, steps=15, fixed=U[0][r])
    direct = metrics(rigid, U[0], f, r)
    sliding = metrics(rigid, V[0], f, r)
    _, flat, _ = unfold(x, f, r)
    ablate = metrics(y, flat, f, r)
    return rows, dict(
        key=k,
        D=D,
        first_wall_K=metrics(x, U[0], f, r)[0],
        last_wall_K=metrics(y, U[-1], f, r)[0],
        rigid_K=direct[0],
        registered_K=sliding[0],
        harmonic_only_K=ablate[0],
        joint_K=max(row["K"] for row in rows),
    )


def job(k):
    out = []
    for D in [4, 8]:
        r, a = assess(k, D)
        print(
            k,
            D,
            [round(max(x[h] for x in r), 5) for h in ["K", "scale", "edge"]],
            sum(x["geometry_pass"] for x in r),
            sum(x["pattern_pass"] for x in r),
            r[0]["orientations"],
            min(x["areaA"] for x in r),
            flush=True,
        )
        out.append((r, a))
    return out


if __name__ == "__main__":
    Path("fits").mkdir(exist_ok=True)
    with ProcessPoolExecutor(2) as ex:
        out = sum(ex.map(job, studies), [])
        csvwrite("geometry65.csv", sum([q[0] for q in out], []))
        csvwrite("ablation65.csv", [q[1] for q in out])
