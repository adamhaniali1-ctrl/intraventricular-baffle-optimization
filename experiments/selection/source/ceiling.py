from compare import *
from math import comb


def ceiling():
    out = []
    for a in rows("baseline"):
        if int(a["budget"]) != 4:
            continue
        k = a["key"]
        valid = [
            r for r in rows("designs") if r["key"] == k and r["A4w0"] and r["B3w0"]
        ]
        cap = float(valid[0]["cap"])
        picks = a["picks"].split()
        strict = [r for r in valid if float(r["B3w0"]) <= cap]
        best = lambda candidates: min(
            [float(a["A4w0"]) for a in candidates], default=None
        )
        chosen = [r for r in strict if r["id"] in picks]
        regret = (best(chosen) / best(strict) - 1) * 100 if chosen else None
        two = [r for r in valid if r["set"] == "original" and r["complete"] == "True"]
        robust = [
            r
            for r in two
            if max(float(r["B" + d + "w" + b]) for d in "34" for b in "01") <= cap
        ]

        def range_A(r):
            x = [float(r["A" + d + "w" + b]) for d in "46" for b in "01"]
            return [min(x), max(x)]

        hits = sum(
            1
            for i, j in combinations(two, 2)
            if (max(range_A(i)) < min(range_A(j)) or max(range_A(j)) < min(range_A(i)))
        )
        out.append(
            dict(
                key=k,
                ceiling=cap,
                total=len(valid),
                strict=len(strict),
                four_strict=len(chosen),
                bestof4=best(chosen),
                bestofall=best(strict),
                regret_pct=regret,
                random_hit_probability=1
                - comb(len(valid) - len(strict), 4) / comb(len(valid), 4),
                robust=len(robust),
                nonoverlap_A=hits,
                n_pairs=comb(len(two), 2),
            )
        )
    csvwrite("ceiling.csv", out)


if __name__ == "__main__":
    ceiling()
