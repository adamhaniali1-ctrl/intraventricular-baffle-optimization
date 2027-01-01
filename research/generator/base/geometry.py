from grids import *
from project import graphmask
from unmix import Chamber


def csvwrite(path, rows):
    with open(path, "w") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def baseline(key, j):
    return np.array(
        json.load(open(f"proposals/{key}{j-1}.json"))["history"][-1]["strips"], float
    )


def cases(key):
    d = Path("cases") / key
    p = np.load(d / "plans.npz")
    plans = {f"C{i:03}": s for i, s in enumerate(p["plans"])}
    plans.update({f"U{i:03}": s for i, s in enumerate(p["unguided"])})
    plans.update({f"B{j}": baseline(key, j) for j in range(1, 5)})
    return plans


def assess(plan, v, t, h):
    f, r, z = lift(v, t, plan)
    certify(v, f, r, z)
    a = graphmask(plan)
    assert not (a.ravel() & h.lockB).any()
    supported = all(covers(v, z, o) for o in range(-2, 3))
    p = v.copy()
    p[:, 2] += z
    stats, uv, k = unfold(p, f, r)
    x, y = v[r, :2].T
    clearance = np.hypot(np.maximum(abs(x - 7) - 1, 0), np.maximum(y - 4.25, 0))
    length = np.linalg.norm(v[r] - np.roll(v[r], -1, axis=0), axis=1)
    # A deterministic synthetic soft caution band. Never replaces hard exclusions.
    stitch = float(np.dot(length, 1 + 2 * np.exp(-(clearance**2) / 2)))
    i, j = (np.indices((112, 112)) + 0.5) / 8
    gap = sample(z, i, j)
    frac = np.minimum(
        np.clip((i[:, 0] - 1.5) / 3, 0, 1), np.clip((12.5 - i[:, 0]) / 3, 0, 1)
    )
    sections = gap.sum(1) / 8
    A = float(np.sum(frac**2 * 8 / np.maximum(1.0e-10, (gap**3).sum(1))) / 8)
    B = float(((6 - gap).sum(0) / 8).min())
    mid = float(sections[40:72].min())
    # No acceptance if an earlier gate fails. Limits are research settings only.
    reason = "ok"
    for test, name in [
        (not supported, "opening"),
        (stats["flips"] or stats["cross"], "flatten_overlap"),
        (stats["Kmax"] > 1.08, "K"),
        (stats["strain_proxy"] > 0.35, "scale"),
        (stats["seam_distortion"] > 0.25, "edge"),
    ]:
        if test:
            reason = name
            break
    return dict(
        status=reason,
        A=A,
        B=B,
        mid=mid,
        stitch=stitch,
        length=float(length.sum()),
        volume=float(gap.sum() / 64),
        **stats,
    )


def audit(key):
    d = Path("cases") / key
    h = Chamber(key)
    v, t = wall(h.chart)
    v.setflags(write=False)
    t.setflags(write=False)
    rows = []
    sha = hashlib.sha256(v.tobytes() + t.tobytes()).hexdigest()
    for name, plan in cases(key).items():
        metrics = assess(plan, v, t, h)
        rows.append(dict(id=name, **metrics))
    assert sha == hashlib.sha256(v.tobytes() + t.tobytes()).hexdigest()
    csvwrite(d / "audit.csv", rows)
    from collections import Counter

    print(key, Counter(r["status"] for r in rows), flush=True)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(4) as ex:
        list(ex.map(audit, keys))
