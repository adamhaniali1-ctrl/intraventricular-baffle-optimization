from evaluate import *


def replay():
    with open("predictions.csv") as f:
        data = list(csv.DictReader(f))
    with open("source/S1_targets.csv") as f:
        cases = list(csv.DictReader(f))
    stress = []
    diagnostic = []
    for k in studies:
        c = [a for a in cases if a["study"] == k]
        cap = float(c[0]["cap"])
        ids = [a["design"] for a in c]
        room = np.array([float(a["min_area_B"]) for a in c])
        y = np.log([[float(a["A"]), float(a["B"])] for a in c])
        first = pick(None, cap, room, ids)[0]
        for mode in ["room", *dict.fromkeys(q["mode"] for q in data)]:
            d = [a for a in data if a["mode"] == mode and a["study"] == k]
            if mode == "room":
                obs = None
                adjust = y * 0.0
            else:
                assert [a["id"] for a in d] == ids
                obs = np.log([[float(a["predA"]), float(a["predB"])] for a in d])
                adjust = obs + (y[first] - obs[first])
                test = np.arange(34) != first
                diagnostic.append(
                    dict(
                        mode=mode,
                        study=k,
                        anchor=ids[first],
                        **{
                            t + u: np.mean(abs(np.expm1(z[test, i] - y[test, i]))) * 100
                            for t, z in [("raw", obs), ("cal", adjust)]
                            for i, u in enumerate("AB")
                        }
                    )
                )
            # Between any two adjacent true or predicted B values the decision is constant.
            a = max(0.95 * cap, np.exp(y[:, 1].min()))
            b = 1.2 * cap
            edges = np.unique(np.clip(np.exp(np.r_[y[:, 1], adjust[:, 1]]), a, b))
            edges = np.unique(np.r_[edges, a, b])
            total = best = err = worst = 0
            for lo, hi in zip(edges, edges[1:]):
                bound = (lo + hi) / 2
                idx = pick(obs, bound, room, ids, y[first])
                assert idx[0] == first
                q = np.where(y[:, 1] <= np.log(bound))[0]
                hits = [j for j in idx if j in q]
                mass = (hi - lo) / (b - a)
                if len(hits):
                    total += mass
                    e = 100 * np.expm1(min(y[hits, 0]) - min(y[q, 0]))
                    if abs(e) < 1e-9:
                        best += mass
                    err += mass * e
                    worst = max(worst, e)
            stress.append(
                dict(
                    mode=mode,
                    study=k,
                    feasible_fraction=(b - a) / (0.25 * cap),
                    hit=total,
                    exact=best,
                    conditional_excess=err / total if total else None,
                    worst=worst,
                )
            )
    write("continuous", stress)
    write("anchor_errors", diagnostic)
    out = []
    for mode in dict.fromkeys(q["mode"] for q in stress):
        r = [a for a in stress if a["mode"] == mode]
        d = [a for a in diagnostic if a["mode"] == mode]
        m = dict(
            mode=mode,
            **{
                n: round(np.mean([q[n] for q in r]), 5)
                for n in ["hit", "exact", "conditional_excess"]
            },
            worst=round(max(q["worst"] for q in r), 3)
        )
        if d:
            for n in ["rawA", "rawB", "calA", "calB"]:
                m[n] = round(np.mean([q[n] for q in d]), 3)
        else:
            for n in ["rawA", "rawB", "calA", "calB"]:
                m[n] = ""
        out.append(m)
    write("stress", out)


if __name__ == "__main__":
    replay()
