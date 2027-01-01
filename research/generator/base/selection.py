from geometry import *
from collections import Counter


def read(path):
    out = []
    for row in csv.DictReader(open(path)):
        out.append(
            {k: (v if k in ("id", "status") else float(v)) for k, v in row.items()}
        )
    return out


def qualified(rows):
    return [r for r in rows if r["status"] == "ok" and r["mid"] >= 9 and r["B"] >= 42]


def front(rows):
    if not rows:
        return []
    z = np.array(
        [[r["A"], -r["B"], r["area"], r["stitch"], r["strain_proxy"]] for r in rows]
    )
    return [
        r
        for i, r in enumerate(rows)
        if not np.any((z <= z[i]).all(1) & (z < z[i]).any(1))
    ]


def screening(rows, plans):
    # Keep both extremes, then fill gaps in performance and 3D shape.
    if not rows:
        return []
    y = np.array([[np.log(r["A"]), -r["B"]] for r in rows])
    y = (y - y.min(0)) / np.maximum(np.ptp(y, axis=0), 1.0e-12)
    feat = []
    x, w = np.indices((56, 56)).reshape(2, -1) / 4 + 0.125
    for r in rows:
        l, u, h = extents(plans[r["id"]], x)
        p = np.clip((w - l) / (u - l), 0, 1)
        feat.append(4 * p * (1 - p) * h)
    feat = np.array(feat)
    picked = []
    for a in [0, 1]:
        idx = np.lexsort((y[:, 1 - a], y[:, a]))[0]
        if idx not in picked:
            picked.append(idx)

    def dist(idx):
        shape = abs(feat - feat[idx]).sum(1) / np.maximum(feat, feat[idx]).sum(1)
        return np.sqrt(np.sum((y - y[idx]) ** 2, 1) + shape**2)

    score = np.minimum.reduce([dist(i) for i in picked])
    while len(picked) < len(rows):
        score[picked] = -1
        k = np.argmax(score)
        picked.append(k)
        score = np.minimum(score, dist(k))
    return [rows[i] for i in picked]


def select(key):
    dest = Path("cases") / key
    h = Chamber(key)
    v, t = wall(h.chart)
    gs = [grid(v, *g) for g in grids]
    plans = cases(key)
    data = read(dest / "audit.csv")
    bounds = json.load(open(dest / "trace.json"))["0.5"][-1]["bound"]
    selected = []
    archive = []
    summary = {}
    for arm in ["C", "U", "B"]:
        group = [r for r in data if r["id"].startswith(arm)]
        ok = qualified(group)
        pool = front(ok)
        archive += pool
        options = screening(pool, plans) if arm != "B" else ok
        kept = []
        failed = []
        for r in options:
            if len(kept) >= 4:
                break
            plan = plans[r["id"]]
            f, loop, z = lift(v, t, plan)
            stats = [routes(g, z) for g in gs]
            passed = sum(all(rs) for rs, *_ in stats)
            islands = max(max(oa / sa, ob / sb) for _, _, _, oa, sa, ob, sb in stats)
            hard = h.hard(graphmask(plan), 0.5)
            if passed != 5 or hard is None:
                failed.append(r["id"])
                continue
            assert hard >= bounds - 1e-6
            result = dict(
                **r,
                pick=len(kept) + 1,
                grids=passed,
                max_island_fraction=islands,
                graph_upper=hard,
                graph_lower=bounds,
                gap_percent=100 * (hard / bounds - 1)
            )
            kept.append(result)
        summary[arm] = dict(
            generated=len(group),
            qualifying=len(ok),
            front=len(pool),
            failures=failed,
            shortlist=len(kept),
        )
        selected += kept
    csvwrite(dest / "front.csv", archive)
    csvwrite(dest / "selected.csv", selected)
    (dest / "counts.json").write_text(json.dumps(summary, indent=2))
    print(key, [summary[a]["shortlist"] for a in "CUB"], flush=True)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(4) as ex:
        list(ex.map(select, keys))
