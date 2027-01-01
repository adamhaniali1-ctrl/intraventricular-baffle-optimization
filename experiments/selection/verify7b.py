from compare7b import *
import hashlib


def verify():
    n = 0
    d = sw.read("source/designs8.csv")
    assert (
        len(d)
        == 240
        == len(set(x["sha256"] for x in d))
        == len(set((x["base"], x["template"]) for x in d))
    )
    assert not set(cases) & set(x["study"] for x in sw.read("s4/source/S1_targets.csv"))
    for k in cases:
        f = np.load("source/maps8/" + k + ".npz")
        for r in [r for r in d if r["case"] == k]:
            assert (
                hashlib.sha256(f["gap"][int(r["slot"])].tobytes()).hexdigest()
                == r["sha256"]
            )
    endpoints = {}
    picks = {}
    for row in sw.read("paths7b.csv"):
        k = row["study"]
        name = row["plan"]
        c, y, b = get(k, plans[name][0])
        lo, hi = map(float, (row["low"], row["high"]))
        assert abs(endpoints.get((k, name), 1.0) - lo) < 1e-9
        endpoints[k, name] = hi
        if hi - lo < 1e-11:
            continue
        for f in (0.18, 0.82):
            cap = (lo + f * (hi - lo)) * b
            log = []

            def obs(i):
                assert i not in log
                log.append(i)
                return y[i].copy()

            p, w = choose(c, cap, obs, name)
            assert (
                p == log
                and len(p) == int(row["count"])
                and " ".join(c.ids[i] for i in p) == row["picks"]
            )
            assert len(p) == 4 or (
                name
                in [
                    "matched",
                    "both",
                    "five",
                    "compact",
                    "compact_matched",
                    "geometry5",
                    "scalar5",
                    "tuned5",
                ]
                and len(p) == 5
            )
            assert w == min((i for i in p if y[i, 1] <= cap), key=lambda i: y[i, 0])
            opt = min(
                (i for i in range(len(y)) if y[i, 1] <= cap), key=lambda i: y[i, 0]
            )
            assert row["winner"] == c.ids[w] and row["best"] == c.ids[opt]
            assert abs(float(row["extra"]) - 100 * (y[w, 0] / y[opt, 0] - 1)) < 1e-7
            assert choose(
                c, cap, lambda i: y[i] if i in p else np.array([1000.0, 0.00001]), name
            ) == (p, w)
            if name in ("both", "compact"):
                other, _ = choose(
                    c,
                    cap,
                    lambda i: y[i],
                    "matched" if name == "both" else "compact_matched",
                )
                assert len(other) == len(p) and other[:4] == p[:4]
            n += 1
    assert len(endpoints) == len(cases) * len(plans) and all(
        abs(h - 1.6) < 1e-10 for h in endpoints.values()
    )
    print(
        "PASS",
        n,
        "interior replay checks. Unique candidate templates and shapes. No duplicate tests. Matched optional cost.",
    )
    print("Eligible pairs:", sum(len(loadrecords(k)[0]) for k in cases))


if __name__ == "__main__":
    verify()
