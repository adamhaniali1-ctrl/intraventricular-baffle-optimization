from enumerate_pool import *
from scipy.stats import spearmanr
from scipy.spatial.distance import cdist
from itertools import combinations


def pareto(v):
    return np.array([not np.any((v <= i).all(1) & (v < i).any(1)) for i in v])


def hv(y):
    y = y[np.argsort(y[:, 0])]
    return np.dot(np.diff(np.r_[y[:, 0], 1.1]), 1.1 - np.minimum.accumulate(y[:, 1]))


def scaled(x):
    return (x - x.min(0)) / np.maximum(np.ptp(x, axis=0), 1.0e-10)


def compare_budget(v, p, budget):
    truth = scaled(v)
    heat = scaled(p)
    full = hv(truth)
    chosen = []
    while len(chosen) < budget:
        j = max(
            (q for q in range(len(p)) if q not in chosen),
            key=lambda q: hv(heat[chosen + [q]]),
        )
        chosen.append(j)
    groups = np.array(list(combinations(range(len(v)), budget)), int)
    z = truth[groups]
    z = np.take_along_axis(z, np.argsort(z[:, :, 0], axis=1)[:, :, None], axis=1)
    diff = np.diff(z[:, :, 0], axis=1, append=1.1)
    scores = (
        np.sum(diff * (1.1 - np.minimum.accumulate(z[:, :, 1], axis=1)), axis=1) / full
    )
    ours = hv(truth[chosen]) / full
    return chosen, ours, scores.mean(), scores.max()


def descriptors(k, n, j, amp):
    x, y, f, r, z, d = design(k, n, j, 4, amp, config(k)[1])
    ii, jj = (np.indices((112, 112)) + 0.5) / 8
    flow = inside(ii, jj, mapped(k)[0]).sum(1)
    q = flow / flow.sum() - (abs(ii[:, 0] - 11) < 1.5) / 24
    weights = (q.cumsum() - q / 2) ** 2
    field0 = sample(z, ii, jj)
    proxy = np.sum(weights / np.maximum((field0**3).sum(1), 1.0e-10))
    areaB = 84 - field0.sum(0).max() / 8
    W = np.bincount(wall(field(k))[1].ravel(), minlength=len(z)) / (12 * 16)
    return (proxy, -areaB), W * z


def separated(D, t):
    # Greedy independent subset. A lower bound, never an exact count claim.
    left = np.arange(len(D))
    keep = []
    while len(left):
        idx = left[np.argmin((D[np.ix_(left, left)] < t).sum(1))]
        keep.append(idx)
        left = left[D[idx, left] >= t]
    return keep


def main():
    table = []
    counts = []
    bench = []
    pairs = []
    for k in valid_keys:
        cap = float(next(a["cap"] for a in rows("decisions65") if a["key"] == k))
        main0 = [
            dict(r, rail=config(k)[0])
            for r in rows("accepted65")
            if r["key"] == k and r["screen"] == "True"
        ]
        more = rows(k + "-extra")
        g = []
        Z = []
        for ix, r in enumerate(main0 + more):
            n, j = int(r["rail"]), r["source"]
            p, z = descriptors(k, n, j, float(r["amplitude"]))
            a = dict(
                key=k,
                id=str(n) + "/" + j,
                set="original" if ix < 14 else "expanded",
                height_scale=r["amplitude"],
                proxyA=p[0],
                roomB=-p[1],
                cap=cap,
            )
            rr = []
            for wall0 in [0, 1]:
                for side, D in [("A", 4), ("B", 3), ("A", 6), ("B", 4)]:
                    path = Path(f"runs/{k}-{n}-{j}-{wall0}-{D}-{side}.json")
                    val = None
                    if ix < 14 or (
                        wall0 == 0
                        and ((side == "A" and D == 4) or (side == "B" and D == 3))
                    ):
                        rec = json.load(open(path))
                        rr.append(rec)
                        assert (
                            np.isclose(rec["amp"], float(r["amplitude"]))
                            and rec["index"] == 0
                        )
                        if rec["passed"]:
                            val = rec["extended" if side == "A" else "core"]
                    a[side + str(D) + "w" + str(wall0)] = val
            a.update(
                complete=all(z["passed"] for z in rr),
                seconds=sum(z["runtime"] for z in rr),
            )
            table.append(a)
            g.append(a)
            Z.append(z)
        for tag in ("original", "expanded", "pooled", "two_walls"):
            ids = [
                i
                for i, r in enumerate(g)
                if (
                    r["set"] == tag
                    or tag == "pooled"
                    or (tag == "two_walls" and r["set"] == "original")
                )
                and (
                    r["complete"]
                    if tag == "two_walls"
                    else None not in (r["A4w0"], r["B3w0"])
                )
            ]
            raw = [g[i] for i in ids]
            v = np.array([[r["A4w0"], r["B3w0"]] for r in raw])
            if tag == "two_walls":
                amounts = np.array(
                    [
                        [
                            [
                                r["A" + str(a) + "w" + str(w)],
                                r["B" + str(b) + "w" + str(w)],
                            ]
                            for a, b in [(4, 3), (6, 4)]
                            for w in [0, 1]
                        ]
                        for r in raw
                    ]
                )
                v = amounts.max(1)
            p = np.array([[r["proxyA"], -r["roomB"]] for r in raw])
            frontier = pareto(v)
            under = v[:, 1] <= cap
            D = distances(np.stack([Z[i] for i in ids]))
            F = np.max(
                abs(v[:, None] - v[None, :]) / np.maximum(v[:, None], v[None, :]),
                axis=2,
            )
            keep = separated(F[np.ix_(frontier, frontier)], 0.10)
            representatives = np.where(frontier)[0][keep]
            if tag == "original":
                for i, j in combinations(range(len(v)), 2):
                    pairs.append(
                        dict(
                            key=k,
                            id1=raw[i]["id"],
                            id2=raw[j]["id"],
                            distance=D[i, j],
                            difference=F[i, j],
                        )
                    )
            if tag == "pooled":
                for i, r in enumerate(raw):
                    r.update(
                        front=frontier[i], under=under[i], rep=i in representatives
                    )
                for b in [2, 4]:
                    picks, score, random, opt = compare_budget(v, p, b)
                    bench.append(
                        dict(
                            key=k,
                            budget=b,
                            geometry=score,
                            random_mean=random,
                            oracle=opt,
                            picks=" ".join(raw[q]["id"] for q in picks),
                        )
                    )
            counts.append(
                dict(
                    key=k,
                    group=tag,
                    n=len(raw),
                    Amin=v[:, 0].min(),
                    Amax=v[:, 0].max(),
                    Bmin=v[:, 1].min(),
                    Bmax=v[:, 1].max(),
                    corrA=spearmanr(p[:, 0], v[:, 0]).statistic,
                    corrB=spearmanr(p[:, 1], v[:, 1]).statistic,
                    front=int(frontier.sum()),
                    separated_front=len(keep),
                    under_cap=int(under.sum()),
                    front_under_cap=int((frontier & under).sum()),
                    geom10=len(separated(D, 0.10)),
                    geom15=len(separated(D, 0.15)),
                    pairs10=int(np.triu(F >= 0.1, 1).sum()),
                    totalpairs=len(v) * (len(v) - 1) // 2,
                    front_ids=" ".join(
                        r["id"] for i, r in enumerate(raw) if frontier[i]
                    ),
                )
            )
    for name, r in [
        ("designs", table),
        ("counts", counts),
        ("baseline", bench),
        ("pairs", pairs),
    ]:
        csvwrite(name + ".csv", r)


if __name__ == "__main__":
    main()
