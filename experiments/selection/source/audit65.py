from sheet65 import *
from concurrent.futures import ProcessPoolExecutor


def metrics(X, uv, f, r):
    a, b = levels(X, uv, f)
    du = np.diff(uv[np.r_[r, r[0]]], axis=0)
    dx = np.diff(X[np.r_[r, r[0]]], axis=0)
    seam = np.max(abs(np.linalg.norm(du, axis=1) / np.linalg.norm(dx, axis=1) - 1))
    e = uv[f[:, 1]] - uv[f[:, 0]]
    g = uv[f[:, 2]] - uv[f[:, 0]]
    flips = np.sum(e[:, 0] * g[:, 1] - e[:, 1] * g[:, 0] <= 1e-10)
    return np.array(
        [a.max(), max(b.max(), 1 / b.min()) - 1, seam, flips + crosses(uv[r])]
    )


def check(q):
    return bool(np.all(q <= [1.08, 0.35, 0.25, 0]))


def testpair(a):
    k, j = a
    x, y, f, r, z, d = adapt(k, j)
    U, m = common([x, y], f, r, steps=35)
    q = np.maximum(*[metrics(X, u, f, r) for X, u in zip([x, y], U)])
    return dict(key=k, id=j, K=q[0], scale=q[1], seam=q[2], bad=int(q[3]), ok=check(q))


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        csvwrite(
            "pair65.csv",
            list(
                ex.map(
                    testpair,
                    [(a["key"], a["id"]) for a in csv.DictReader(open("ranked.csv"))],
                )
            ),
        )
