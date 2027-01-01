from select6 import *
from functools import lru_cache

dev = ["original", "new", "freshB"]
keys = ["000", "025", "035"]
modes = ["net75", "simple75", "score"]
swload = lru_cache(None)(sw.load)


def experiments(groups, plans, name):
    paths = []
    curves = []
    summary = []
    fixed = []
    for mode, method, scale in plans:
        label = dict(mode=mode, method=method, scale=scale)
        per = []
        for g in groups:
            for k in keys:
                c, y, b = swload(g, k, mode)
                t, p, v = sw.audit(c, y, b, method, scale)
                for dest, src in [(paths, p), (curves, v), (fixed, t)]:
                    dest.extend([dict(**label, pool=g, study=k, **r) for r in src])
                per.append(v[-1])
        metrics = {
            h: (max if h == "worst" else np.mean)([r[h] for r in per])
            for h in ("hit", "exact", "avg", "large", "worst")
        }
        summary.append(dict(**label, **metrics))
    for label, v in [
        ("paths", paths),
        ("summary", summary),
        ("curves", curves),
        ("fixed", fixed),
    ]:
        sw.write(name + "_" + label + ".csv", v)
    for r in sorted(
        summary, key=lambda x: x["avg"] + 20 * x["large"] + 100 * (1 - x["hit"])
    )[:12]:
        print(
            r["mode"],
            r["method"],
            r["scale"],
            *(round(float(r[k]), 4) for k in ("hit", "exact", "avg", "large", "worst")),
        )


if __name__ == "__main__":
    plans = [(m, a, 1.0) for m in modes for a in ["greedy", "adaptive"]]
    plans += [
        (m, f"try{step}_{margin}_{kind}", s)
        for m in modes
        for step, margin in [(4, 0), (4, 10), (3, 10), (2, 10)]
        for kind in ["flat", "local"]
        for s in [0.5, 1.0, 2.0]
    ]
    experiments(dev, plans, "dev6")
