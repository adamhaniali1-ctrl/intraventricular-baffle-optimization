from simulate_pool import *
from flow65 import domains
from sim import simulate
import hashlib


def port():
    a = 2 * np.pi * np.arange(64) / 64
    return np.c_[3 + 1.68 * np.cos(a), 7 + 1.68 * np.sin(a), a * 0]


def geometry():
    ws = np.load("walls_rep.npz")
    rng = np.random.default_rng(281228)
    ordered = sorted(
        [
            dict(r, pool=g)
            for g in ("new", "freshB", "freshC", "freshD")
            for r in rows(g)
        ],
        key=lambda r: float(r["min_area_B"]),
    )
    exclude = {
        (r["base"], r["template"]) for r in rows("designs7") if int(r["slot"]) % 2 == 0
    }
    ordered = [r for r in ordered if (r["study"], r["design"]) not in exclude]
    blocks = np.array_split(np.array(ordered, dtype=object), 24)
    shuffled = [rng.permutation(q) for q in blocks]
    fresh = sorted(
        [dict(r, pool="unseen") for r in rows("unseen")],
        key=lambda r: float(r["min_area_B"]),
    )
    supplement = [
        rng.permutation(q) for q in np.array_split(np.array(fresh, dtype=object), 24)
    ]
    assert len({(r["study"], r["design"]) for r in ordered}) == 258
    Path("maps_rep").mkdir(exist_ok=True)
    keep = []
    hashes = set()
    for n, key in enumerate(ws.files):
        wallv, t = wall(field(ws[key]), 8)
        zs = []
        for i, q in enumerate(shuffled):
            r = q[n] if n < 6 else supplement[i][n - 6]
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
        np.savez_compressed(
            "maps_rep/" + key + ".npz", wall=wallv, gap=zs, inlet=port()
        )
        print(key, "geometry OK", flush=True)
    csvwrite("designs_rep.csv", keep)


if __name__ == "__main__":
    geometry()
