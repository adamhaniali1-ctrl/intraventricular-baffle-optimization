"""Compare selectors at paired budgets. Each function in choose sees only its own outcomes."""

from fifth6 import operate, policy, sw, main, np, json
from pathlib import Path
from functools import lru_cache

cases = ["%03d" % i for i in range(11, 21)]
plans = {
    "full": ("centered", "greedy", 1.0),
    "geometry_tuned": ("simple75", "soft3u", 12.0),
    "geometry": ("simple75", "greedy", 1.0),
    "scalar": ("simple", "greedy", 1.0),
    "grid": ("grid", "greedy", 1.0),
    "gridB": ("gridB", "greedy", 1.0),
    "no_exchange": ("unlinked", "greedy", 1.0),
    "no_relative": ("absolute", "greedy", 1.0),
    "no_grid": ("no_grid", "greedy", 1.0),
    "no_local": ("centered", "static", 1.0),
    "challenge": ("centered", *main[1:]),
    "both": ("centered", "both", 1.0),
    "matched": ("centered", "matched", 1.0),
    "five": ("centered", "always", 1.0),
}
plans.update(
    compact=("no_grid", "both", 1.0),
    compact_matched=("no_grid", "matched", 1.0),
    compact_four=("no_grid", *main[1:]),
    tuned5=("simple75", "soft3u", 12.0),
    scalar5=("simple", "greedy", 1.0),
    geometry5=("simple75", "greedy", 1.0),
)


def choose(c, cap, observe, plan):
    _, method, scale = plans[plan]
    if method in ("both", "matched", "always"):
        return operate(c, cap, observe, method)
    p, s, _, w = policy.run(
        c, cap, observe, method, 5 if plan.endswith("5") else 4, scale
    )
    return p, w


@lru_cache(None)
def loadrecords(k):
    d = []
    valid = []
    for j in range(24):
        pair = []
        for s in "AB":
            t = json.load(open("source/runs8/%s-%02d-%s.json" % (k, j, s)))
            assert (t["study"], t["slot"], t["side"]) == (k, j, s)
            if t["passed"]:
                assert (
                    t["steps"] > 0
                    and abs(t["flux_err"]) < 0.001
                    and t["mach"] < 0.15
                    and t["discard"] < 0.01
                    and t["value"] > 0
                    and t["pressure"] > 0
                )
                assert t["value"] == t["extended" if s == "A" else "core"]
                pair.append(t["value"])
        if len(pair) == 2:
            d.append(pair)
            valid.append(j)
    assert len(valid) >= 20
    return valid, np.array(d)


@lru_cache(None)
def get(k, mode):
    valid, y = loadrecords(k)
    a = np.array(valid) + 24 * cases.index(k)
    with np.load("prior7b.npz") as d:
        c = sw.Candidates(
            [k + "-%02d" % j for j in valid], d["room"][a], d[mode][:, a], d["geom"][a]
        )
    return c, y, y[c.anchor, 1]


def evaluate(k, name):
    mode, method, scale = plans[name]
    c, y, b = get(k, mode)
    l = b
    h = 1.60 * b
    if method in ("matched", "both"):
        rules = [("greedy", 1.0, 5), (*main[1:], 4)]
    elif name == "five":
        rules = [("greedy", 1.0, 5)]
    else:
        rules = [(method, scale, 5 if name.endswith("5") else 4)]
    points = [l, h, 1.25 * b]
    for m, s, n in rules:
        for a, z, p in sw.walk(c, y, l, h, m, s, n=n):
            points.extend([a, z])
    # Split also at measured eligibility changes for scoring only.
    pts = np.unique(np.clip(np.r_[points, y[:, 1]], l, h))
    rows = []
    for a, z in zip(pts, pts[1:]):
        cap = (a + z) / 2
        p, w = choose(c, cap, lambda j: y[j].copy(), name)
        o, g, e = sw.assess(y, p, cap)
        assert g == w and w is not None and p[0] == c.anchor
        rows.append(
            dict(
                study=k,
                plan=name,
                low=a / b,
                high=z / b,
                count=len(p),
                picks=" ".join(c.ids[i] for i in p),
                winner=c.ids[w],
                best=c.ids[o],
                extra=e,
                passing=int((y[:, 1] <= cap).sum()),
            )
        )
    return rows


def metrics(r, lim):
    q = [z for z in r if z["low"] < lim - 1.0e-13]
    w = np.array([min(z["high"], lim) - z["low"] for z in q])
    assert abs(w.sum() - (lim - 1)) < 1e-10
    e = np.array([z["extra"] for z in q])
    avg = lambda v: float(np.average(v, weights=w))
    return dict(
        queries=avg([z["count"] for z in q]),
        exact=avg(e < 1e-8),
        avg=avg(e),
        large=avg(e > 10),
        worst=float(e.max()),
        options=avg([z["passing"] for z in q]),
        winners=len(set(z["best"] for z in q)),
    )


def calc():
    allpaths = []
    per = []
    agg = []
    paired = []
    for name in plans:
        for k in cases:
            r = evaluate(k, name)
            allpaths.extend(r)
            for lim in (1.6, 1.25):
                per.append(dict(plan=name, study=k, limit=lim, **metrics(r, lim)))
    for lim in (1.6, 1.25):
        grab = lambda name: [r for r in per if r["limit"] == lim and r["plan"] == name]
        for name in plans:
            q = grab(name)
            agg.append(
                dict(
                    plan=name,
                    limit=lim,
                    **{
                        h: (max if h == "worst" else np.mean)([z[h] for z in q])
                        for h in (
                            "queries",
                            "exact",
                            "avg",
                            "large",
                            "worst",
                            "options",
                            "winners",
                        )
                    }
                )
            )
        for own, other in [("full", m) for m in plans if m != "full"] + [
            ("both", "matched"),
            ("compact", "compact_matched"),
            ("compact", "both"),
            ("both", "tuned5"),
            ("both", "scalar5"),
            ("both", "geometry5"),
            ("compact", "tuned5"),
            ("compact", "geometry5"),
            ("compact", "scalar5"),
        ]:
            diff = np.array(
                [a["avg"] - b["avg"] for a, b in zip(grab(own), grab(other))]
            )
            rng = np.random.default_rng(271226)
            boot = np.mean(rng.choice(diff, (50000, len(diff)), replace=True), axis=1)
            lo, hi = np.quantile(boot, [0.025, 0.975])
            paired.append(
                dict(
                    limit=lim,
                    method=own,
                    against=other,
                    wins=sum(diff < -1e-8),
                    ties=sum(abs(diff) <= 1.0e-8),
                    losses=sum(diff > 1e-8),
                    mean=diff.mean(),
                    lower=lo,
                    upper=hi,
                )
            )
    for f, g in [
        ("paths7b", allpaths),
        ("perwall7b", per),
        ("summary7b", agg),
        ("paired7b", paired),
    ]:
        sw.write(f + ".csv", g)
    for r in agg[: len(plans)]:
        print(
            r["plan"],
            *(round(r[h], 4) for h in ("queries", "exact", "avg", "large", "worst"))
        )


if __name__ == "__main__":
    calc()
