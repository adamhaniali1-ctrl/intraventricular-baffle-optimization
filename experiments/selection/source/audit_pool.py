from compare import *
from scipy.stats import hypergeom
from packing import upper


def summarize():
    results = []
    for k in studies:
        profiles = qualified(read("cases/" + k + "/audit.csv"))
        nprof = len({tuple(plans(k)[a["id"]][:, 2]) for a in profiles})
        if k not in valid_keys:
            assert np.min(preflight(k)) < 0
            continue
        g = rows(k + "-screen")
        pool = rows(k + "-pool")
        N = len(pool)
        assert {int(t["idx"]) for t in g if t["fixed"] == "True"} == {
            int(q["idx"]) for q in pool if int(q["rail"]) == config(k)[0]
        }
        d = np.load(k + "-D.npy")
        index = [int(x["idx"]) for x in g if x["pattern"] == "True"]
        # Coarse criteria are a necessary condition for full screening.
        mask = np.array([int(x["idx"]) for x in g if x["pattern"] == "False"])
        kept = np.setdiff1d(np.arange(N), mask)
        hits = sum(r["pattern"] == r["random"] == "True" for r in g)
        assert sum(r["random"] == "True" for r in g) == 96
        totals = np.arange(N + 1)
        plausible = totals[
            (hypergeom.cdf(hits, N, totals, 96) >= 0.025)
            & (hypergeom.sf(hits - 1, N, totals, 96) >= 0.025)
        ]
        r = dict(
            key=k,
            archive=len(profiles),
            profiles=nprof,
            attempted=len(rows(k + "-all")),
            pool=N,
            screened=len(g),
            observed_pass=len(index),
            fixed_pass=sum(a["fixed"] == a["pattern"] == "True" for a in g),
            random_pass=hits,
            projection=round(hits * N / 96),
            lo=plausible.min(),
            hi=plausible.max(),
        )
        for threshold in (5, 10, 15, 20):
            sep = separated(d[np.ix_(index, index)], threshold / 100)
            union = [index[j] for j in sep]
            assert (
                np.min(d[np.ix_(union, union)] + np.eye(len(union))) >= threshold / 100
            )
            u, L = upper(d[np.ix_(kept, kept)], threshold / 100)
            rawupper = next(
                int(a["upper"])
                for a in rows("packing")
                if a["key"] == k and float(a["distance"]) == threshold / 100
            )
            r["confirmed" + str(threshold)] = len(union)
            r["upper" + str(threshold)] = min(u, rawupper)
            if threshold == 10:
                csvwrite(k + "-distinct.csv", [pool[q] for q in union])
        results.append(r)
        print(r)
    csvwrite("summary.csv", results)


if __name__ == "__main__":
    summarize()
