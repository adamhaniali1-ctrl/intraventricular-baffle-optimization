from flow65 import *


def checkwide(job):
    k, n, amp, taper = job
    x, y, f, r, z, d = design(k, n, sources[k], 4, amp, taper)
    U, m = common([x, y], f, r, steps=26)
    vals = np.max([metrics(X, u, f, r) for X, u in zip([x, y], U)], 0)
    i, j = (np.indices((112, 112)) + 0.5) / 8
    areas = [
        sample(g, i, j, 4).sum(1)[40:72].min() / 8
        for g in [z, z + y[:, 2] - x[:, 2] - d]
    ]
    return dict(
        key=k, n=n, amp=amp, taper=taper, area=min(areas), K=vals[0], ok=check(vals)
    )


if __name__ == "__main__":
    jobs = [
        (k, n, amp, taper)
        for k, amp, taper in [("000", 1.02, 2.5), ("025", 1, 1), ("035", 1, 1)]
        for n in ([0, 5, 9, 11] if k != "025" else []) + list(range(12, 24))
    ]
    with ProcessPoolExecutor(4) as ex:
        a = list(ex.map(checkwide, jobs))
    csvwrite("wide65.csv", a)
    for k in studies:
        print(k, [r["n"] for r in a if r["key"] == k and r["ok"] and r["area"] >= 9])
