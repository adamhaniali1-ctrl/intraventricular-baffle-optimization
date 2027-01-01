from validate65 import *


def pooltest(job, details=False):
    k, j = job[:2]
    n, t, amp = config(k)
    if len(job) > 2:
        amp = job[2]
    x, y, f, r, z, d = design(k, n, j, 4, amp, t)
    shapes = [x + b * (y - x) for b in betas]
    U, m = common(shapes, f, r, steps=45)
    i, l = (np.indices((112, 112)) + 0.5) / 8
    results = []
    for b in sorted(set([*betas, 0.05, 0.175, 0.375, 0.625, 0.875])):
        p = min(np.searchsorted(betas, b, side="right"), len(betas) - 1)
        a = (b - betas[p - 1]) / (betas[p] - betas[p - 1])
        uv = U[p - 1] + a * (U[p] - U[p - 1])
        X = x + b * (y - x)
        vals = metrics(X, uv, f, r)
        g = z + b * (y[:, 2] - x[:, 2] - d)
        assert abs(g[z == 0]).max() < 1.0e-10
        g[z == 0] = 0
        gap = sample(g, i, l)
        A = gap.sum(1)[40:72].min() / 8
        B = ((6 - gap).sum(0) / 8).min()
        results.append([*vals, A, B])
    m = np.array(results)
    wc = m.max(0)
    A, B = m.min(0)[4:]
    passed = check(wc[:4])
    rim = all(margin(railset(k)[n], q) > 0 for q in mapped(k))
    result = dict(
        key=k,
        source=j,
        amplitude=amp,
        K=wc[0],
        scale=wc[1],
        seam=wc[2],
        intersections=wc[3],
        areaA=A,
        areaB=B,
        pattern=passed,
        screen=bool(passed and A >= 9 and B >= 42 and rim),
    )
    return (result, U[0][r]) if details else result


if __name__ == "__main__":
    rows = list(csv.DictReader(open("ranked.csv")))
    jobs = []
    dups = []
    for k in studies:
        seen = {}
        for a in rows:
            if a["key"] != k:
                continue
            j = a["id"]
            token = tuple(plans(k)[j][:, 2])
            if token not in seen:
                seen[token] = j
                jobs.append((k, j))
            dups.append(dict(key=k, source=j, representative=seen[token]))
    csvwrite("origins65.csv", dups)
    with ProcessPoolExecutor(4) as ex:
        results = list(ex.map(pooltest, jobs))
        csvwrite("cohort65.csv", results)
        for k in studies:
            print(
                k,
                len([a for a in results if a["key"] == k]),
                sum(a["pattern"] for a in results if a["key"] == k),
                sum(a["screen"] for a in results if a["key"] == k),
            )
        # Recheck any pattern failure after reducing height. Keep rejected attempts.
        attempts = []
        recovered = []
        for record in results:
            final = record
            if not record["pattern"]:
                for ratio in [0.95, 0.90, 0.85]:
                    a = pooltest(
                        (record["key"], record["source"], ratio * record["amplitude"])
                    )
                    attempts.append(a)
                    if a["screen"]:
                        final = a
                        break
            recovered.append(final)
        if attempts:
            csvwrite("retries65.csv", attempts)
        csvwrite("accepted65.csv", recovered)
