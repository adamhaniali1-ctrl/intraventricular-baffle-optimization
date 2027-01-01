from compare7b import *
from select6 import forecast

qs = json.load(open("cal6.json"))


def audit():
    results = []
    detail = []
    for k in cases:
        c, y, b = get(k, "centered")
        for f in [1.0, 1.15, 1.30, 1.45, 1.60]:
            p, _ = choose(c, b * f, lambda i: y[i], "full")
            for n in (1, 3, 4):
                if n == 1 and f != 1.0:
                    continue
                mu, s, t = forecast(c, p[:n], y[p[:n]])
                r = [i for i in range(len(y)) if i not in p[:n]]
                for j in [0, 1]:
                    e = abs(np.log(y[r, j]) - mu[r, j])
                    for mode, a in [
                        ("raw", 1.645 * s[r, j]),
                        ("cal", qs[str(n)][j] * t[r, j]),
                    ]:
                        detail.append(
                            dict(
                                study=k,
                                n=n,
                                limit=f,
                                side="AB"[j],
                                method=mode,
                                covered=np.mean(e <= a),
                                mean_width=np.mean(2 * a),
                                score=np.mean(2 * a + 20 * np.maximum(e - a, 0)),
                            )
                        )
    for n in (1, 3, 4):
        for side in "AB":
            for m in ["raw", "cal"]:
                r = [
                    v
                    for v in detail
                    if v["n"] == n and v["side"] == side and v["method"] == m
                ]
                results.append(
                    dict(
                        n=n,
                        side=side,
                        method=m,
                        **{
                            h: np.mean([z[h] for z in r])
                            for h in ("covered", "mean_width", "score")
                        }
                    )
                )
    sw.write("bands7b.csv", results)
    sw.write("bands7b_detail.csv", detail)


if __name__ == "__main__":
    audit()
