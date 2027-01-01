"""Station labels derived from simulated velocity, never from static pressure differences."""

from build7 import (
    domains,
    inside,
    simulate,
    Path,
    json,
    np,
    lru_cache,
    ProcessPoolExecutor,
)
import sys


@lru_cache(2)
def load(k):
    with np.load(
        (
            "maps7"
            if int(k) <= 10
            else (
                "maps8" if int(k) <= 20 else "maps_final" if int(k) < 32 else "maps_rep"
            )
        )
        + "/"
        + k
        + ".npz"
    ) as f:
        return dict(f)


def station_profile(mask, uv, axis, D, axial):
    # Central derivatives in lattice units, odd ghost across mid-link no-slip walls.
    xyz = np.array(np.where(mask))
    u = uv[:, :3].astype(float)
    field = np.zeros(tuple(np.array(mask.shape) + 2) + (3,))
    field[tuple(xyz + 1)] = u
    valid = np.pad(mask, 1)
    deriv = []
    for q in range(3):
        d = np.eye(3, dtype=int)[:, q, None]

        def sample(delta):
            idx = tuple(xyz + 1 + delta)
            return np.where(valid[idx][:, None], field[idx], -u)

        deriv.append((sample(d) - sample(-d)) * 0.5)
    G = np.stack(deriv, axis=2)
    e = 0.5 * np.square(G + G.transpose(0, 2, 1)).sum((1, 2))
    bands = np.bincount(np.floor(axial).astype(int), weights=e, minlength=14)
    assert len(bands) == 14 and bands.sum() > 0
    return (bands / bands.sum()).tolist()


def run(job, live=False):
    k, j, s, mode = job
    path = Path("outputs_final") / mode / f"{k}-{j:02}-{s}.json"
    if not live and path.exists():
        return
    D = (4 if s == "A" else 3) + int(mode == "fine")
    g = load(k)
    v = g["wall"]
    z = g["gap"][j]
    if mode == "redraw":
        x, y = v[:, :2].T
        # Smooth local deviation of the shared partition, bounded by 2% of fixture height.
        change = 0.12 * np.sin(np.pi * x / 14) * np.cos(2 * np.pi * (y - 7) / 14)
        z = z + change * np.minimum(z / 0.6, 1)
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
    rate = 1.4 if mode == "fast" else 1.0
    info, uv = simulate(
        mask,
        inlet,
        outlet,
        int(s == "B"),
        axial,
        mid,
        D,
        limit=30000 if mode == "fine" else 22000,
        Re=12 * rate,
        U=0.02 * rate,
    )
    val = info["extended" if s == "A" else "core"] * rate**2
    ok = (
        info["steps"] > 0
        and abs(info["flux_err"]) < 0.001
        and info["mach"] < 0.15
        and discard < 0.01
        and info["pressure"] > 0
        and val > 0
    )
    p = station_profile(mask, uv, int(s == "B"), D, axial)
    item = dict(
        study=k,
        slot=j,
        side=s,
        D=D,
        passed=bool(ok),
        value=val,
        discard=discard,
        profile=p,
        mode=mode,
        rate=rate,
        **info,
    )
    if live:
        if not ok:
            raise ArithmeticError("solver quality check failed")
        return item
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(item, default=float))
    tmp.replace(path)
    if not ok:
        print("failed", job, flush=True)


def joblist(mode):
    for k in (
        [32, 33, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45]
        if mode == "rep"
        else (
            range(1, 21)
            if mode == "local"
            else (
                [21, 22, 23, 24, 26, 27, 28, 29, 30, 31]
                if mode == "test"
                else [21, 22, 23, 24]
            )
        )
    ):
        idx = (
            range(0, 24, 2)
            if mode == "local" and k <= 10
            else (
                [0, 6, 12, 18, 23]
                if mode == "local"
                else range(24) if mode in ("test", "rep") else range(1, 24, 2)
            )
        )
        for j in idx:
            for s in "AB":
                yield ("%03d" % k, j, s, mode)


if __name__ == "__main__":
    for mode in sys.argv[1:]:
        (Path("outputs_final") / mode).mkdir(parents=True, exist_ok=True)
        with ProcessPoolExecutor(6) as ex:
            list(ex.map(run, joblist(mode)))
        print(mode, "complete", flush=True)
