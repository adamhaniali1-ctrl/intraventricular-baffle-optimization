from compare import *


def reserve():
    out = []
    for k in valid_keys:
        items = [r for r in rows("designs") if r["key"] == k]
        v = np.array([[float(r["A4w0"]), float(r["B3w0"])] for r in items])
        p = np.array([[float(r["proxyA"]), -float(r["roomB"])] for r in items])
        g = scaled(p)
        truth = scaled(v)
        indexes = [np.argmin(p[:, 1])]
        while len(indexes) < 4:
            indexes.append(
                max(
                    [i for i in range(len(items)) if i not in indexes],
                    key=lambda i: hv(g[indexes + [i]]),
                )
            )
        ok = np.flatnonzero(v[:, 1] <= float(items[0]["cap"]))
        hits = np.intersect1d(ok, indexes)
        out.append(
            dict(
                key=k,
                picks=" ".join(items[i]["id"] for i in indexes),
                hits=len(hits),
                coverage=hv(truth[indexes]) / hv(truth),
                regret_pct=(
                    100 * (v[hits, 0].min() / v[ok, 0].min() - 1) if len(hits) else None
                ),
            )
        )
    csvwrite("reserve.csv", out)


if __name__ == "__main__":
    reserve()
