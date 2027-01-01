from simulate_pool import *
from flow65 import domains
from sim import simulate
import hashlib


def port():
    a = 2 * np.pi * np.arange(64) / 64
    return np.c_[3 + 1.68 * np.cos(a), 7 + 1.68 * np.sin(a), a * 0]


def geometry():
    ws = np.load("walls8.npz")
    rng = np.random.default_rng(271227)
    ordered = sorted(
        [
            dict(r, pool=g)
            for g in ("new", "freshB", "freshC", "freshD")
            for r in rows(g)
        ],
        key=lambda r: float(r["min_area_B"]),
    )
    blocks = np.array_split(np.array(ordered, dtype=object), 24)
    shuffled = [rng.permutation(q) for q in blocks]
    assert len({(r["study"], r["design"]) for r in ordered}) == 378
    Path("maps8").mkdir(exist_ok=True)
    keep = []
    hashes = set()
    for n, key in enumerate(ws.files):
        wallv, t = wall(field(ws[key]), 8)
        zs = []
        for i, q in enumerate(shuffled):
            r = q[n]
            _, _, _, _, z, _ = design(
                r["study"],
                int(r["rail"]),
                r["source"],
                8,
                float(r["amplitude"]),
                float(r["taper"]),
            )
            xx, yy = wallv[:, :2].T
            amount = rng.uniform(-0.07, 0.07)
            z = z * (1 + amount * np.sin((xx - 3) * np.pi / 8))
            assert z.min() >= 0 and z.max() < 6
            for D in (4, 8):
                x, y = (np.indices((14 * D,) * 2) + 0.5) / D
                h = sample(z, x, y, 8)
                assert (
                    h[
                        inside(x, y, port())
                        | ((abs(x - 11) < 1.5) & (abs(y - 7) < 1.5))
                    ].min()
                    > 0
                )
            check = hashlib.sha256(z.tobytes()).hexdigest()
            assert check not in hashes
            hashes.add(check)
            keep.append(
                dict(
                    case=key,
                    slot=i,
                    base=r["study"],
                    template=r["design"],
                    pool=r["pool"],
                    tilt=amount,
                    room=84 - h.sum(0).max() / 8,
                    sha256=check,
                )
            )
            zs.append(z)
        np.savez_compressed("maps8/" + key + ".npz", wall=wallv, gap=zs, inlet=port())
        print(key, "geometry OK", flush=True)
    csvwrite("designs8.csv", keep)


@lru_cache(1)
def data7(k):
    return dict(np.load("maps8/" + k + ".npz"))


def solve7(job):
    k, j, s = job
    D = 4 if s == "A" else 3
    path = Path("runs8") / f"{k}-{j:02}-{s}.json"
    if path.exists():
        return
    g = data7(k)
    v = g["wall"]
    z = g["gap"][j]
    a = v.copy()
    a[:, 2] += z
    mask, x, y, i, m, floor, discard = domains(a, a, z, z * 0, 0, D, s)
    if s == "A":
        pi = inside(x, y, g["inlet"])
        po = (abs(x - 11) < 1.5) & (abs(y - 7) < 1.5)
        inlet = pi[i, m] & floor
        outlet = po[i, m] & floor
        assert inlet.sum() == pi.sum() and outlet.sum() == po.sum()
        axial = x[i, m]
        mid = (axial > max(5.0, axial[inlet].max() + 0.75)) & (axial < 9)
    else:
        inlet = m == 0
        outlet = m == 14 * D - 1
        axial = y[i, m]
        mid = (axial >= 3) & (axial < 11)
    info, _ = simulate(mask, inlet, outlet, int(s == "B"), axial, mid, D, limit=22000)
    val = info["extended" if s == "A" else "core"]
    ok = (
        info["steps"] > 0
        and abs(info["flux_err"]) < 0.001
        and info["mach"] < 0.15
        and discard < 0.01
        and info["pressure"] > 0
        and val > 0
    )
    path.write_text(
        json.dumps(
            dict(
                study=k,
                slot=j,
                side=s,
                D=D,
                passed=bool(ok),
                value=val,
                discard=discard,
                **info,
            ),
            default=float,
        )
    )
    if not ok:
        print("FAIL", job, flush=True)


if __name__ == "__main__":
    if not Path("designs8.csv").exists():
        geometry()
    Path("runs8").mkdir(exist_ok=True)
    jobs = [(r["case"], int(r["slot"]), s) for r in rows("designs8") for s in "AB"]
    with ProcessPoolExecutor(6) as ex:
        list(ex.map(solve7, jobs))
