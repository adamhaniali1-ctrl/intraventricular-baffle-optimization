from fifth6 import *
from pathlib import Path


def close(a, b):
    assert abs(float(a) - float(b)) < 1e-8, (a, b)


count = 0
for k in keys:
    previous = set()
    for group in dev + ["freshC", "freshD"]:
        c, y, b = swload(group, k, "net75")
        assert not previous.intersection(c.ids)
        previous.update(c.ids)
        assert len(c.ids) == (24 if group == "freshD" else 34)
for group in ["freshC", "freshD", "wallD"]:
    study = group if group != "freshC" else "holdout6"
    for k in keys:
        c, y, b = swload(group, k, "net75")
        assert np.all(y > 0) and np.isfinite(y).all()
        for j, name in enumerate(c.ids):
            for h, suf, field in [(0, "4-A", "extended"), (1, "3-B", "core")]:
                z = json.load(
                    open(
                        "source/runs/"
                        + k
                        + "-"
                        + name.replace("/", "-")
                        + "-"
                        + str(int(group == "wallD"))
                        + "-"
                        + suf
                        + ".json"
                    )
                )
                assert (
                    z["passed"]
                    and z["steps"] > 0
                    and z["index"] == 0
                    and z["mach"] < 0.15
                    and abs(z["flux_err"]) < 0.001
                    and z["discard"] < 0.01
                )
                close(z[field], y[j, h])
    for five in [False, True]:
        rows = sw.read(group + "_fivepaths.csv" if five else study + "_paths.csv")
        pieces = {}
        for row in rows:
            k = row["study"]
            m = row["mode"]
            method = row.get("method")
            scale = row.get("scale")
            c, y, b = swload(group, k, "net75" if five else m)
            l, h = float(row["lo"]), float(row["hi"])
            label = (k, m, method, scale)
            close(pieces.get(label, 0.95), l)
            pieces[label] = h
            if h - l < 1e-11:
                continue
            for frac in [0.19, 0.81]:
                cap = (l + frac * (h - l)) * b
                asked = []

                def lookup(i):
                    assert i not in asked
                    asked.append(i)
                    return y[i].copy()

                def apply(fn):
                    if five:
                        return operate(c, cap, fn, m)
                    p, s, u, w = policy.run(c, cap, fn, method, 4, float(scale))
                    return p, w

                p, w = apply(lookup)
                assert p == asked and len(p) == int(row.get("count", 4)) and len(p) <= 5
                assert " ".join(c.ids[i] for i in p) == row["picks"]
                assert ("" if w is None else c.ids[w]) == row["selected"]
                allok = [i for i in range(len(y)) if y[i, 1] <= cap]
                top = min(allok, key=lambda i: y[i, 0], default=None)
                assert ("" if top is None else c.ids[top]) == row["opt"]
                ok = [i for i in p if y[i, 1] <= cap]
                assert w == min(ok, key=lambda i: y[i, 0], default=None)
                if w is not None:
                    close(row["extra"], 100 * (y[w, 0] / y[top, 0] - 1))
                assert apply(
                    lambda i: y[i] if i in p else np.array([0.001, 1000.0])
                ) == (p, w)
                count += 1
        for edge in pieces.values():
            close(edge, 1.20)
    first = sw.read(study + "_summary.csv")
    f = sw.read(group + "_five_summary.csv")
    for j in range(2):
        for key in ("exact", "avg", "large", "worst", "hit"):
            close(first[j][key], f[1 - j][key])
    close(f[2]["count"], f[3]["count"])
    assert float(f[2]["avg"]) <= float(f[0]["avg"]) + 1e-8
print(
    "PASS. Verified 492 solver outputs, disjoint candidate IDs, and",
    count,
    "policy replays including hidden-label perturbation.",
)
