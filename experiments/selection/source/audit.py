import json, csv, statistics, math
from pathlib import Path


def read(name):
    return list(csv.DictReader(open(name + ".csv")))


def write(name, g):
    with open(name + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, g[0])
        w.writeheader()
        w.writerows(g)


def get(k, r, s, d, w):
    n, j = r["id"].split("/")
    data = json.load(open(f"runs/{k}-{n}-{j}-{w}-{d}-{s}.json"))
    assert (
        data["passed"]
        and data["index"] == 0
        and data["mach"] < 0.15
        and data["flux_err"] < 0.001
        and data["discard"] < 0.01
    )
    assert (
        data["key"] == k
        and data["rail"] == int(n)
        and data["source"] == j
        and data["wall"] == w
        and data["D"] == d
        and data["side"] == s
    )
    return data["extended" if s == "A" else "core"]


def evaluate(g, sel, cap):
    def best(f):
        return min((a for a in f if a["B"] <= cap), key=lambda a: a["A"], default=None)

    opt = best(g)
    hit = best(sel)
    return dict(
        qualified=sum(i["B"] <= cap for i in g),
        picked_ok=sum(i["B"] <= cap for i in sel),
        best=opt["id"] if opt else "",
        found=hit["id"] if hit else "",
        excess_pct=round(100 * (hit["A"] / opt["A"] - 1), 3) if hit else "",
        status="hit" if hit else ("miss" if opt else "none in pool"),
    )


def hv(g, sel):
    a = min(r["A"] for r in g)
    b = min(r["B"] for r in g)
    x = max(r["A"] for r in g) - a
    y = max(r["B"] for r in g) - b

    def area(s):
        v = 1.1
        h = 0
        for r in sorted(s, key=lambda i: i["A"]):
            vv = min(v, (r["B"] - b) / y)
            h += (1.1 - (r["A"] - a) / x) * (v - vv)
            v = vv
        return h

    return round(100 * area(sel) / area(g), 3)


def group(k, file):
    return [a for a in read(file) if a["key"] == k]


results = []
sensitivity = []
labels = []
picks = []
summ = []
for k in ("000", "025", "035"):
    g = group(k, "designs")
    # No flow results for ordering the area-only shortlist.
    shortlist = sorted(g, key=lambda r: (-float(r["roomB"]), r["id"]))[:4]
    how = {"room": shortlist}
    for tag, name in [("coverage", "baseline"), ("reserve", "reserve")]:
        ids = next(i for i in group(k, name) if i.get("budget", "4") == "4")[
            "picks"
        ].split()
        how[tag] = [next(r for r in g if r["id"] == j) for j in ids]
    cap = float(g[0]["cap"])
    assert len(g) == 34 and len(set(r["id"] for r in g)) == 34
    for r in g:
        A = get(k, r, "A", 4, 0)
        B = get(k, r, "B", 3, 0)
        assert A == float(r["A4w0"]) and B == float(r["B3w0"])
        r.update(A=A, B=B)
        labels.append(
            dict(
                study=k,
                design=r["id"],
                group=r["set"],
                proxy_A=r["proxyA"],
                min_area_B=r["roomB"],
                A=A,
                B=B,
                cap=cap,
                under_limit=B <= cap,
            )
        )
    for name, sel in how.items():
        for factor in [0.95, 1, 1.05, 1.1, 1.2]:
            results.append(
                dict(
                    study=k,
                    policy=name,
                    multiplier=factor,
                    ceiling=cap * factor,
                    coverage_pct=hv(g, sel),
                    **evaluate(g, sel, cap * factor),
                )
            )
    allchecks = [r for r in g if r["set"] == "original" or r in shortlist]
    for r in allchecks:
        aa = [get(k, r, "A", d, w) for w in [0, 1] for d in [4, 6]]
        bb = [get(k, r, "B", d, w) for w in [0, 1] for d in [3, 4]]
        sensitivity.append(
            dict(
                study=k,
                design=r["id"],
                room_pick=r in shortlist,
                cap=cap,
                A4w0=aa[0],
                A6w0=aa[1],
                A4w1=aa[2],
                A6w1=aa[3],
                B3w0=bb[0],
                B4w0=bb[1],
                B3w1=bb[2],
                B4w1=bb[3],
                passes=sum(v <= cap for v in bb),
            )
        )
        if r in shortlist:
            picks.append(dict(sensitivity[-1], rank=shortlist.index(r) + 1))
        r.update(maxA=max(aa), maxB=max(bb))
    nom = evaluate(g, shortlist, cap)
    best = min(
        [a for a in shortlist if a["maxB"] <= cap],
        key=lambda a: a["maxA"],
        default=None,
    )

    def robust(rows):
        return [dict(r, A=r["maxA"], B=r["maxB"]) for r in rows]

    q = evaluate(robust(allchecks), robust(shortlist), cap)
    summ.append(
        dict(
            study=k,
            nominal=nom["best"],
            nominal_ok=nom["picked_ok"],
            allfour=q["picked_ok"],
            recheck_winner=q["found"],
            recheck_n=len(allchecks),
            recheck_best=q["best"],
            recheck_penalty=q["excess_pct"],
        )
    )
    print(summ[-1])
for t in results:
    if t["policy"] == "room":
        print(
            t["study"],
            t["multiplier"],
            t["qualified"],
            t["status"],
            t["excess_pct"],
            t["coverage_pct"],
        )
assert (
    len(labels) == 102
    and len(sensitivity) == 46
    and len(picks) == 12
    and len(results) == 45
)
for col1, col2 in [
    ("A4w0", "A6w0"),
    ("B3w0", "B4w0"),
    ("A4w0", "A4w1"),
    ("B3w0", "B3w1"),
]:
    rel = [abs(r[col1] / r[col2] - 1) * 100 for r in sensitivity]
    print(col1, col2, statistics.median(rel), max(rel))
for n, o in [
    ("summary", summ),
    ("targets", labels),
    ("pressure_sweep", results),
    ("sensitivity", sensitivity),
    ("room_picks", picks),
]:
    write("S1_" + n, o)
