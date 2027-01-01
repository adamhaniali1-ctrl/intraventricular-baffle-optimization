"""Evaluate a budgeted policy exactly between breakpoints; keep answer key outside policy.py."""

import csv, sys
from pathlib import Path
import numpy as np
from policy import Candidates, rank, run


def read(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def write(path, g):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, list(g[0]))
        w.writeheader()
        w.writerows(g)


def load(group, k, mode):
    with np.load(group + ".npz", allow_pickle=False) as d:
        ids = list(d[k + "_ids"].astype(str))
        pred = d[k + "_" + mode]
        room = d[k + "_room"]
        geom = d[k + "_proxy"]
        y = d[k + "_y"]
        cap = float(d[k + "_cap"])
    return Candidates(ids, room, pred, geom), y, cap


def walk(c, y, lo, hi, method, scale=1.0, n=4):
    # Exactly integrate each policy branch. Only previous observations may set the next query.
    def branch(left, right, picks):
        if len(picks) == n:
            yield left, right, picks
            return
        seen = [y[i] for i in picks]
        _, edges, _ = rank(c, picks, seen, (left + right) / 2, method, scale)
        points = np.unique(
            np.clip(np.r_[left, right, edges, [p[1] for p in seen]], left, right)
        )
        start = left
        last = None
        for a, b in zip(points, points[1:]):
            j = rank(c, picks, seen, (a + b) / 2, method, scale)[0]
            if last is not None and last != j:
                yield from branch(start, a, picks + [last])
                start = a
            last = j
        yield from branch(start, right, picks + [last])

    return branch(lo, hi, [])


def assess(y, idx, bound):
    ok = np.flatnonzero(y[:, 1] <= bound)
    if not len(ok):
        return (-1, -1, None)
    opt = min(ok, key=lambda i: y[i, 0])
    seen = [j for j in idx if y[j, 1] <= bound]
    if not seen:
        return (opt, -1, None)
    win = min(seen, key=lambda i: y[i, 0])
    return opt, win, 100 * (y[win, 0] / y[opt, 0] - 1)


def audit(c, y, base, method, scale=1.0):
    lo = 0.95 * base
    hi = 1.20 * base
    test = []
    trace = []
    out = []
    for factor in [0.95, 1.0, 1.05, 1.10, 1.20]:
        cap = base * factor
        idx, seen, guesses, win = run(c, cap, lambda i: y[i], method, 4, scale)
        opt, got, err = assess(y, idx, cap)
        assert (got == -1 and win is None) or win == got
        test.append(
            dict(
                factor=factor,
                picks=" ".join(c.ids[i] for i in idx),
                opt=c.ids[opt] if opt >= 0 else "",
                selected=c.ids[got] if got >= 0 else "",
                extra=err,
            )
        )
    for l, h, idx in walk(c, y, lo, hi, method, scale):
        # The full response table is consulted only after the path is fixed.
        points = np.unique(np.clip(np.r_[l, h, y[:, 1]], l, h))
        for a, b in zip(points, points[1:]):
            cap = (a + b) / 2
            opt, got, err = assess(y, idx, cap)
            trace.append(
                dict(
                    lo=a / base,
                    hi=b / base,
                    picks=" ".join(c.ids[i] for i in idx),
                    opt=c.ids[opt] if opt >= 0 else "",
                    selected=c.ids[got] if got >= 0 else "",
                    extra=err,
                )
            )
            if opt >= 0:
                out.append((b - a, [assess(y, idx[:s], cap) for s in range(1, 5)]))
    assert abs(sum(x["hi"] - x["lo"] for x in trace) - 0.25) < 1e-9
    total = sum(w for w, e in out)
    if not total:
        raise RuntimeError("pool has no feasible interval")
    curves = []
    for i in range(4):
        valid = [(w, r[i][2]) for w, r in out if r[i][2] != None]
        mass = sum(w for w, _ in valid)
        assert mass > 0
        curves.append(
            dict(
                budget=i + 1,
                feasible=total / (hi - lo),
                hit=mass / total,
                exact=sum(w for w, e in valid if e < 1e-8) / total,
                avg=sum(w * e for w, e in valid) / mass,
                worst=max(e for _, e in valid),
                large=sum(w for w, e in valid if e > 10) / total,
            )
        )
    return test, trace, curves


def experiments(group):
    tests = []
    traces = []
    curves = []
    plans = [
        ("stage3", "room", 1.0),
        ("score", "static", 1.0),
        ("score", "adaptive", 1.0),
    ]
    for m in ("stage3", "centered", "blend"):
        plans.extend((m, s, 1.0) for s in ["static", "greedy", "gain", "adaptive"])
    plans.extend(("blend", "adaptive", s) for s in [0.5, 2.0])
    for mode, method, scale in plans:
        for k in ["000", "025", "035"]:
            c, y, base = load(group, k, mode)
            t, u, v = audit(c, y, base, method, scale)
            for bag, m in zip([tests, traces, curves], [t, u, v]):
                bag.extend(
                    dict(mode=mode, method=method, scale=scale, study=k, **row)
                    for row in m
                )
    write(group + "_fixed.csv", tests)
    write(group + "_paths.csv", traces)
    write(group + "_curves.csv", curves)
    results = []
    for mode, method, scale in plans:
        same = (
            lambda r: r["mode"] == mode
            and r["method"] == method
            and r["scale"] == scale
        )
        q = [r for r in curves if same(r) and r["budget"] == 4]
        assert len(q) == 3
        p = [r for r in tests if same(r) and r["opt"]]
        results.append(
            dict(
                mode=mode,
                method=method,
                scale=scale,
                fixed_best=sum(r["opt"] == r["selected"] for r in p),
                fixed_count=len(p),
                **{
                    n: round((max if n == "worst" else np.mean)([a[n] for a in q]), 6)
                    for n in ["hit", "exact", "avg", "worst", "large"]
                }
            )
        )
    write(group + "_results.csv", results)


if __name__ == "__main__":
    experiments(sys.argv[1])
