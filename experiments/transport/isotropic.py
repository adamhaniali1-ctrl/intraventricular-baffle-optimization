"""Cell-based cubic transport. Flux on shared faces, symmetric norm at cells."""

from score import np, sp, domain, Path, keys, json, time
from scipy.sparse.linalg import splu


def solve(mask, inlet, outlet, D, tol=1e-5):
    N = int(mask.sum())
    grid = np.full(mask.shape, -1, dtype=int)
    grid[mask] = np.arange(N)
    edges = []
    for a in range(3):
        pair = np.stack(
            [np.moveaxis(grid, a, 0)[:-1], np.moveaxis(grid, a, 0)[1:]], -1
        ).reshape(-1, 2)
        edges.append(pair[(pair >= 0).all(1)])
    i, j = np.vstack(edges).T
    b = inlet / inlet.sum() - outlet / outlet.sum()

    def div(f):
        return np.bincount(i, f, N) - np.bincount(j, f, N)

    def norm(a, c):
        return np.sqrt(0.5 * (np.bincount(i, a * a, N) + np.bincount(j, c * c, N)))

    one = np.ones(len(i))
    L = sp.coo_matrix(
        (np.r_[one, one, -one, -one], (np.r_[i, j, i, j], np.r_[i, j, j, i])),
        shape=(N, N),
    ).tocsc()
    inv = splu(L[:-1, :-1], permc_spec="MMD_AT_PLUS_A")

    def potential(rhs):
        return np.r_[inv.solve(rhs[:-1]), 0.0]

    v = potential(b)
    x = v[i] - v[j]
    f = x.copy()
    step = 0.38 / norm(f, f).max()
    for k in range(1, 601):
        h = norm(f, f)
        a = h[i] * f
        c = h[j] * f
        grad = 0.5 * (a + c)
        v = potential(div(grad))
        residual = grad - (v[i] - v[j])
        if k % 5 == 1:
            # Half the sum of the two local dual face values equals the
            # edge potential difference. Apply Young's inequality per cell.
            cost = np.sum(h**3)
            bound = 3 * np.dot(b, v) - 2 * np.sum(
                norm(a - residual, c - residual) ** 1.5
            )
            gap = 1 - bound / cost
            if -1e-7 < gap < tol:
                break
        next_x = f - min(step, 0.43 / h.max()) * residual
        f = next_x + ((k - 1) / (k + 2)) * (next_x - x)
        x = next_x
    err = abs(div(f) - b).sum()
    assert -1e-7 < gap < tol and err < 1e-7, (gap, err)
    return dict(cost=cost * D**3, relgap=gap, balance=err, it=k, n=N)


def run(spec):
    key, j, side, D, phase = spec
    path = Path(f"cell/{key}_{j}_{side}_{D}_{phase}.json")
    if path.exists():
        return
    t = time.monotonic()
    g = domain(key, j, D, side, phase=phase)
    m = solve(*g[:3], D)
    m.update(key=key, j=j, side=side, D=D, phase=phase)
    print(
        path, m["it"], round(m["cost"], 6), round(time.monotonic() - t, 2), flush=True
    )
    path.write_text(json.dumps(m))


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    Path("cell").mkdir(exist_ok=True)
    with ProcessPoolExecutor(2) as pool:
        list(
            pool.map(
                run,
                [
                    (key, j, s, D, h)
                    for s, D, h in [
                        ("A", 4, 0.5),
                        ("B", 2, 0.5),
                        ("A", 4, 0.19),
                        ("B", 2, 0.19),
                    ]
                    for key in keys
                    for j in range(1, 5)
                ],
            )
        )
