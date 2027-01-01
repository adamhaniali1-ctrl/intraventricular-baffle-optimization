from enumerate_pool import *
from base.surface import certify


def pick(k):
    a = rows(k + "-pool")
    D = np.load(k + "-D.npy")
    seq = np.load(k + "-seq.npy")
    # Farthest-first separated sets. Once a point is within 10%, every remaining one is.
    keep = []
    for i in seq:
        if keep and D[i, keep].min() < 0.10:
            break
        keep.append(int(i))
    rng = np.random.default_rng(270120 + k.count("0") + int(k))
    sample_ids = rng.choice(len(a), size=96, replace=False).tolist()
    base = [j for j, q in enumerate(a) if int(q["rail"]) == config(k)[0]]
    selected = list(dict.fromkeys(keep + sample_ids + base))
    return [
        dict(a[i], spread=i in keep, random=i in sample_ids, fixed=i in base)
        for i in selected
    ]


def evaluate(r):
    t0 = time.monotonic()
    k = r["key"]
    j = r["source"]
    n = int(r["rail"])
    x, y, f, s, z, d = design(k, n, j, 4, float(r["amplitude"]), float(r["taper"]))
    U, met = common([x + b * (y - x) for b in betas], f, s, steps=45)
    assert all(np.array_equal(v[s], U[0][s]) for v in U)
    stats = []
    for b in sorted(set([*betas, 0.05, 0.175, 0.375, 0.625, 0.875])):
        p = min(np.searchsorted(betas, b, side="right"), len(betas) - 1)
        t = (b - betas[p - 1]) / (betas[p] - betas[p - 1])
        uv = U[p - 1] + t * (U[p] - U[p - 1])
        stats.append(metrics(x + b * (y - x), uv, f, s))
        if not check(stats[-1]):
            break
    values = np.max(stats, 0)
    return dict(
        **r,
        pattern=check(values),
        K=values[0],
        scale=values[1],
        seam=values[2],
        bad=values[3],
        tested=len(stats),
        sec=time.monotonic() - t0
    )


def screen(jobs, file, workers=3):
    if not jobs:
        return
    print(file, len(jobs), flush=True)
    with ProcessPoolExecutor(workers) as ex, open(file + ".csv", "w") as out:
        for i, result in enumerate(ex.map(evaluate, jobs)):
            if i == 0:
                w = csv.DictWriter(out, fieldnames=list(result))
                w.writeheader()
            w.writerow(result)
            out.flush()
            if i % 25 == 0:
                print(file, i, round(result["sec"], 3), flush=True)


if __name__ == "__main__":
    for k in valid_keys:
        while not Path(k + "-seq.npy").exists():
            time.sleep(2)
        screen(pick(k), k + "-screen")
