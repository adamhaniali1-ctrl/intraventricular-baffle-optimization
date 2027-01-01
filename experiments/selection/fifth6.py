from uncertainty6 import *


def operate(c, limit, observe, mode="both"):
    """Paired, sequential calls only. No more than five results, and no repeated test."""
    p, s, _, _ = policy.run(c, limit, observe, "greedy", 3)
    g = legacy(c, p, s, limit, "greedy")[0]
    u = reserve(c, p, s, limit, *main[1:])[0]

    def ask(j):
        assert j not in p
        val = observe(j)
        if not np.isfinite(val).all() or min(val) <= 0:
            raise ValueError("invalid result")
        s.append(val)
        p.append(j)

    if mode not in ("greedy", "trial", "both", "matched", "always"):
        raise ValueError(mode)
    ask(u if mode == "trial" else g)
    if mode == "always" or (g != u and mode in ("both", "matched")):
        ask(u if mode == "both" else legacy(c, p, s, limit, "greedy")[0])
    win = min(
        [i for i in range(len(p)) if s[i][1] <= limit],
        key=lambda i: s[i][0],
        default=None,
    )
    return p, None if win is None else p[win]


def run5(group):
    rows = []
    tot = []
    for k in keys:
        c, y, b = swload(group, k, "net75")
        lo, hi = 0.95 * b, 1.2 * b
        points = [lo, hi, *y[:, 1]]
        for method, scale, n in [("greedy", 1.0, 5), (*main[1:], 4)]:
            for l, h, p in sw.walk(c, y, lo, hi, method, scale, n=n):
                points.extend([l, h])
        points = np.unique(np.clip(points, lo, hi))
        for m in ["greedy", "trial", "both", "matched", "always"]:
            sub = []
            for l, h in zip(points, points[1:]):
                lim = (l + h) / 2
                p, w = operate(c, lim, lambda j: y[j], m)
                best, got, e = sw.assess(y, p, lim)
                assert (w is None and got == -1) or w == got
                r = dict(
                    study=k,
                    mode=m,
                    lo=l / b,
                    hi=h / b,
                    count=len(p),
                    picks=" ".join(c.ids[j] for j in p),
                    opt=c.ids[best] if best >= 0 else "",
                    selected=c.ids[got] if got >= 0 else "",
                    extra=e,
                )
                rows.append(r)
                if best >= 0:
                    sub.append((h - l, len(p), e))
            assert all(t[2] is not None for t in sub)
            w, n, e = np.array(sub).T
            avg = lambda x: np.average(x, weights=w)
            tot.append(
                dict(
                    study=k,
                    mode=m,
                    count=avg(n),
                    hit=1.0,
                    exact=avg(e < 1e-8),
                    avg=avg(e),
                    large=avg(e > 10),
                    worst=max(e),
                )
            )
    sw.write(group + "_fivepaths.csv", rows)
    sw.write(group + "_five.csv", tot)
    summary = []
    for m in ["greedy", "trial", "both", "matched", "always"]:
        summary.append(
            dict(
                mode=m,
                **{
                    h: (max if h == "worst" else np.mean)(
                        [r[h] for r in tot if r["mode"] == m]
                    )
                    for h in ["count", "hit", "exact", "avg", "large", "worst"]
                }
            )
        )
    sw.write(group + "_five_summary.csv", summary)


if __name__ == "__main__":
    import sys

    for g in sys.argv[1:]:
        run5(g)
