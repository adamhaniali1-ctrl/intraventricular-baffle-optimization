"""Independent diagnostic of fixed candidate rankings. No unmixing optimizer."""

import sys
from pathlib import Path
import numpy as np, scipy.sparse as sp, csv, json, time
from scipy.sparse.linalg import spsolve
from sim import domain, keys


def solve(mask, inlet, outlet, D, tol=1e-6):
    # Normalized edge flow with unit total input. incidence M f = b.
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
    w = np.ones(len(i))
    r = np.r_[i, j, i, j]
    c = np.r_[i, j, j, i]
    for k in range(40):
        L = sp.coo_matrix((np.r_[w, w, -w, -w], (r, c)), shape=(N, N)).tocsc()
        v = np.r_[spsolve(L[:-1, :-1], b[:-1], permc_spec="MMD_AT_PLUS_A"), 0]
        dv = v[i] - v[j]
        f = w * dv
        cost = np.sum(abs(f) ** 3)
        # Optimize the scale of a potential in the dual.
        vscale = (np.dot(b, v) / np.sum(abs(dv) ** 1.5)) ** 2
        bound = np.dot(b, v) * vscale
        gap = 1 - bound / cost
        if gap < tol:
            break
        target = 1 / np.sqrt(np.maximum(abs(dv * vscale), 1e-18))
        w = np.exp(0.25 * np.log(w) + 0.75 * np.log(target))
    err = abs(np.bincount(i, f, N) - np.bincount(j, f, N) - b).sum()
    assert err < 1e-7 and -1e-7 < gap < tol, (err, gap)
    return dict(cost=cost * D**3, relgap=gap, balance=err, it=k + 1, n=N)


def run(spec):
    key, j, side, D, phase = spec
    path = Path(f"out/{key}_{j}_{side}_{D}_{phase}.json")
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

    Path("out").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        list(
            pool.map(
                run,
                [
                    (key, j, s, D, h)
                    for s, D, h in [("A", 4, 0.5), ("B", 2, 0.5)]
                    for key in keys
                    for j in range(1, 5)
                ],
            )
        )
