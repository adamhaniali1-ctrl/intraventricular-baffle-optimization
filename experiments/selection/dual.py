from sweep5 import *
from policy import estimate

studies = ["000", "025", "035"]


def add(group):
    # Fit the geometric pressure surrogate only on the original two other chambers.
    old = np.load("original_gap.npy")[:, 0]
    tar = np.hstack([np.log(load("original", k, "centered")[1][:, 1]) for k in studies])
    cols = np.load(group + "_gap.npy")[:, 0]
    out = dict(np.load(group + ".npz", allow_pickle=False))
    for j, k in enumerate(studies):
        train = np.arange(102) // 34 != j
        coef = np.polyfit(old[train], tar[train], 1)
        rb = np.polyval(coef, np.split(cols, 3)[j])
        base = out[k + "_centered"]
        for name, alpha in [
            ("dual", 0.5),
            ("net75", 0.25),
            ("grid75", 0.75),
            ("grid", 1.0),
        ]:
            pred = base.copy()
            pred[:, :, 1] = base[:, :, 1] * (1 - alpha) + rb * alpha
            out[k + "_" + name] = pred
    np.savez_compressed(group + ".npz", **out)


def run_all(group):
    add(group)
    paths = []
    curves = []
    fixed = []
    results = []
    for m, s in [
        (m, s)
        for m in ["dual", "net75", "grid75", "grid"]
        for s in ("static", "greedy", "adaptive")
    ] + [("dual", "gain"), ("score", "greedy")]:
        for k in studies:
            c, y, cap = load(group, k, m)
            u, v, w = audit(c, y, cap, s)
            for bag, vals in zip([fixed, paths, curves], [u, v, w]):
                bag.extend(
                    dict(mode=m, method=s, scale=1.0, study=k, **row) for row in vals
                )
        f = [r for r in fixed if r["mode"] == m and r["method"] == s and r["opt"]]
        t = [
            r
            for r in curves
            if r["mode"] == m and r["method"] == s and r["budget"] == 4
        ]
        results.append(
            dict(
                mode=m,
                method=s,
                scale=1.0,
                fixed_best=sum(r["selected"] == r["opt"] for r in f),
                fixed_count=len(f),
                **{
                    n: round((max if n == "worst" else np.mean)([a[n] for a in t]), 6)
                    for n in ["hit", "exact", "avg", "worst", "large"]
                }
            )
        )
    for label, g in [
        ("curves", curves),
        ("paths", paths),
        ("fixed", fixed),
        ("results", results),
    ]:
        write(group + "_dual_" + label + ".csv", g)


if __name__ == "__main__":
    run_all(sys.argv[1])
