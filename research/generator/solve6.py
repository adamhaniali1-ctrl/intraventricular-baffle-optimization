from rim6 import *
from sim import domain, simulate
from concurrent.futures import ProcessPoolExecutor


def solve(job):
    k, j, D, ix = job
    out = Path("fluid") / f"{k}-{j}-{D}.json"
    if out.exists():
        raise FileExistsError(out)
    q = mapped(k)
    mask, _, outlet, axial, _, pts, discard = domain(k, j, D, "A")
    x, y = (np.indices(mask.shape[:2]) + 0.5) / D
    i, l, h = np.nonzero(mask)
    floor = mask.argmax(-1)[i, l] == h
    records = []
    for a in ix:
        loop = q[a]
        gap, buffer = margins(plans(k)[j], loop)
        info = dict(key=k, id=j, index=a, D=D, margin=gap, buffer=buffer, passed=False)
        records.append(info)
        if gap <= 0 or buffer <= 0:
            info["status"] = "boundary" if gap <= 0 else "depth"
            continue
        port = inside(x, y, loop)
        inlet = port[i, l] & floor
        info.update(port_cells=int(port.sum()), lost=int(port.sum() - inlet.sum()))
        if inlet.sum() != port.sum() or inlet.sum() < 4 or np.any(inlet & outlet):
            info["status"] = "grid"
            continue
        # Sampling window across the entire route after its last inflow cell.
        mid = (axial > max(5.0, axial[inlet].max() + 0.75)) & (axial < 9)
        assert mid.any()
        results, _ = simulate(mask, inlet, outlet, 0, axial, mid, D, limit=22000)
        passed = (
            results["steps"] > 0
            and results["flux_err"] < 0.001
            and results["mach"] < 0.15
            and discard < 0.01
            and results["pressure"] > 0
        )
        info.update(
            discard=discard,
            **results,
            passed=bool(passed),
            status="ok" if passed else "solver",
        )
    out.write_text(json.dumps(records, default=float, allow_nan=False))
    print(k, j, D, sum(r["passed"] for r in records), len(ix), flush=True)


def run(jobs):
    Path("fluid").mkdir(exist_ok=True)
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(solve, jobs))


if __name__ == "__main__":
    run(
        [
            (k, old(k)[i]["id"], 4, list(range(23)))
            for i in range(16)
            for k in studies
            if i < len(old(k))
        ]
    )
