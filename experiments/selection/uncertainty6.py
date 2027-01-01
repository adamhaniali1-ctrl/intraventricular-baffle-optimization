from experiment6 import *
import json

lock = json.load(open("lock6.json"))
main = lock["primary"]


def check(groups, n):
    out = []
    for g in groups:
        for k in keys:
            c, y, b = swload(g, k, main[0])
            for f in [0.95, 1.0, 1.05, 1.10, 1.20]:
                p, s, _, _ = policy.run(c, b * f, lambda j: y[j], main[1], n, main[2])
                mu, seed, local = forecast(c, p, s)
                r = [j for j in range(len(y)) if j not in p]
                out.append(
                    np.stack([abs(np.log(y[r]) - mu[r]), seed[r], local[r]], axis=1)
                )
    return np.vstack(out).transpose(1, 0, 2)


def calibrate():
    qs = {}
    for n in (1, 3, 4):
        e, s, t = check(dev, n)
        qs[str(n)] = np.quantile(e / t, 0.9, axis=0, method="higher").tolist()
    json.dump(qs, open("cal6.json", "w"), indent=2)
    return qs


def interval(groups, qs):
    rows = []
    for n in (1, 3, 4):
        err, s, t = check(groups, n)
        for label, r in [("raw", 1.645 * s), ("cal", t * qs[str(n)])]:
            for j, side in enumerate("AB"):
                e = err[:, j]
                u = r[:, j]
                rows.append(
                    dict(
                        n=n,
                        band=label,
                        route=side,
                        count=len(e),
                        coverage=np.mean(e <= u),
                        mean_log_width=np.mean(2 * u),
                        interval_score=np.mean(2 * u + 20 * np.maximum(e - u, 0)),
                    )
                )
    return rows


def flag(c, p, s, cap, qs):
    inc = min((x for x, z in s if z <= cap), default=None)
    if inc is None:
        return [], []
    mu, _, t = forecast(c, p, s)
    lower = np.exp(mu[:, 1] - qs["4"][1] * t[:, 1])
    ids = [i for i in c.order if i not in p and np.exp(mu[i, 0]) * 1.1 < inc]
    return [i for i in ids if lower[i] <= cap], lower[ids]


def review(groups, qs):
    rows = []
    for g in groups:
        for k in keys:
            c, y, b = swload(g, k, main[0])
            paths = sw.audit(c, y, b, *main[1:])[1]
            total = marked = miss = caught = 0.0
            for r in paths:
                if r["extra"] is None:
                    continue
                p = [c.ids.index(j) for j in r["picks"].split()]
                s = y[p]
                l, h = r["lo"] * b, r["hi"] * b
                _, edges = flag(c, p, s, (l + h) / 2, qs)
                # With fixed observations and incumbent, review starts at the first crossing.
                width = h - max(l, min(h, min(edges, default=h)))
                total += h - l
                marked += width
                if r["extra"] > 10:
                    miss += h - l
                    caught += width
            rows.append(
                dict(
                    group=g,
                    study=k,
                    review=marked / total,
                    large=miss / total,
                    caught=caught / total,
                )
            )
    return rows


if __name__ == "__main__":
    qs = calibrate()
    sw.write("development_bands.csv", interval(dev, qs))
    sw.write("development_flags.csv", review(dev, qs))
