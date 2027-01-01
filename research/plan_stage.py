"""Use the live rim in the Stage 6.5 fixture, then run the frozen selector and paired solves."""

import json, csv, sys, time, hashlib
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "generator"))
import rim6, cohort65 as gen
from profile_calc import station_profile

# Original modules both import a module named geometry. Keep their distinct bindings.
old_geometry = sys.modules.pop("geometry")
sys.path.insert(0, str(ROOT / "selector"))
import selector_final as model
from benchmark import forecast
from geometry import inside, x, y


def progress(n, message):
    print(f"{n}|{message}", flush=True)


def dump(p, info):
    p.write_text(
        json.dumps(info, allow_nan=False, default=float, separators=(",", ":"))
    )


def compute(v, z, q, side):
    D = 4 if side == "A" else 3
    a = v.copy()
    a[:, 2] += z
    mask, X, Y, i, j, floor, discard = gen.domains(a, a, z, z * 0, 0, D, side)
    if side == "A":
        port = gen.inside(X, Y, q)
        end = (abs(X - 11) < 1.5) & (abs(Y - 7) < 1.5)
        enter = port[i, j] & floor
        leave = end[i, j] & floor
        if (
            enter.sum() != port.sum()
            or leave.sum() != end.sum()
            or (enter & leave).any()
        ):
            raise ValueError("Inlet or outlet failed the grid check")
        axial = X[i, j]
        mid = (axial > max(5.0, axial[enter].max() + 0.75)) & (axial < 9)
    else:
        enter = j == 0
        leave = j == 14 * D - 1
        axial = Y[i, j]
        mid = (axial >= 3) & (axial < 11)
    if min(enter.sum(), leave.sum()) < 4:
        raise ValueError("Missing flow port")
    result, uv = gen.simulate(
        mask, enter, leave, int(side == "B"), axial, mid, D, limit=22000
    )
    # Match Algorithm 3 training probes, including extended A instead of the port pressure.
    val = result["extended" if side == "A" else "core"]
    if not (
        result["steps"] > 0
        and abs(result["flux_err"]) < 0.001
        and result["mach"] < 0.15
        and discard < 0.01
        and result["pressure"] > 0
        and val > 0
        and np.isfinite(val)
    ):
        raise ArithmeticError("Simulation failed numerical checks")
    return dict(
        value=float(val),
        steps=int(result["steps"]),
        fluxError=float(result["flux_err"]),
        discarded=float(discard),
        mach=float(result["mach"]),
        D=D,
        profile=station_profile(mask, uv, int(side == "B"), D, axial),
    )


def main(k, folder, limit=None):
    src = json.loads((folder / "rim.json").read_text())
    p = src["prediction"]
    if not src["consistent"]:
        raise ValueError(
            "Fresh MRI estimates differ from the Slicer reference. Review required."
        )
    rim6.bind_inputs(k, p, src["scenarios"])
    qs = rim6.mapped(k)
    stats = rim6.data(k)[1]
    progress(2, "Checking all 23 estimated opening contours")
    bound = gen.preflight(k)
    defaults = next(r for r in csv.DictReader(open("decisions65.csv")) if r["key"] == k)
    cap = float(defaults["cap"]) if limit is None else float(limit)
    if not 0 < cap <= 10:
        raise ValueError("Check the research limit")
    result = dict(
        study=k,
        diagnostic=src["diagnostic"],
        hash=p["source_sha256"],
        model="MRI-only baseline",
        area=stats[0]["area_mm2"],
        scenarios=stats,
        consistent=True,
        cap=cap,
        standardLimit=float(defaults["cap"]),
        margin=float(bound.min()),
        flags=[int(i) for i in np.flatnonzero(bound <= 0)],
        rows=[],
        tested=[],
        rejected=[],
        choice=None,
        shortlist=[],
        review=True,
        domain="Local research chamber with artificial ports. Values in benchmark units only.",
    )

    def finish(status):
        result["status"] = status
        dump(folder / "result.json", result)
        progress(4, status)

    if result["flags"]:
        return finish("Opening requires review")
    n, t, amp = gen.config(k)
    P = gen.railset(k)[n]
    result["rail"] = n
    if min(gen.margin(P, q) for q in qs) <= 0:
        return finish("Seam requires review")
    # Source profiles are the upstream search bank, not stored selected outcomes.
    unique = {}
    for rec in csv.DictReader(open("ranked.csv")):
        if rec["key"] == k:
            j = rec["id"]
            unique.setdefault(tuple(gen.plans(k)[j][:, 2]), j)
    shapes = {}
    ids = []
    gaps = []
    wall = None
    for ix, j in enumerate(unique.values()):
        progress(2, f"Fitting sheet {ix+1} of {len(unique)} · {j}")
        for factor in [1.0, 0.95, 0.90, 0.85]:
            row, uv = gen.pooltest((k, j, amp * factor), details=True)
            if row["pattern"] or row["screen"] or factor == 0.85:
                break
        if not row["screen"]:
            result["rejected"].append(row)
            continue
        a, b, f, r, z, d = gen.design(k, n, j, 8, row["amplitude"], t)
        w = a.copy()
        w[:, 2] -= z
        if wall is None:
            wall = w
        if not np.allclose(w, wall, rtol=0, atol=1e-10):
            raise ValueError("Support surface changed")
        if z.min() < -1e-9 or z.max() >= 6 or np.max(abs(z[r])) > 1e-8:
            raise ValueError("Invalid patch geometry")
        h = z[-(112**2) :].reshape(112, 112)
        if any(np.allclose(h, h2) for h2 in gaps):
            continue
        gaps.append(h)
        ids.append(j)
        shapes[j] = (w, z, b, d)
        # True Stage 6.5 mesh indices. All sheets share the same support vertex ordering.
        pts = np.unique(f)
        dump(
            folder / (j + ".json"),
            dict(
                points=a[pts].round(6).tolist(),
                faces=np.searchsorted(pts, f).tolist(),
                seam=np.searchsorted(pts, r).tolist(),
                flat=uv.round(6).tolist(),
                source=j,
            ),
        )
        result["rows"].append(row)
    if len(ids) < 5:
        return finish("Too few designs for the selector")
    V, F = gen.wall(gen.field(k), 8)
    assert np.allclose(wall, V)
    assert np.allclose(V[-(112**2) :, :2], np.stack([x, y], -1).reshape(-1, 2))
    inlet = inside(x, y, qs[0][:, :2])

    def height(X, Y):
        return gen.sample(wall[:, 2], X, Y, 8)

    ports = []
    for loop in [
        qs[0][:, :2],
        np.array([[9.5, 5.5], [12.5, 5.5], [12.5, 8.5], [9.5, 8.5]]),
    ]:
        a = (
            loop[:, None, :]
            + (np.roll(loop, -1, axis=0) - loop)[:, None, :]
            * np.arange(20)[None, :, None]
            / 20
        )
        a = a.reshape(-1, 2)
        ports.append(np.c_[a, height(*a.T)].round(6).tolist())
    dump(
        folder / "wall.json",
        dict(points=wall.round(6).tolist(), faces=F.tolist(), ports=ports),
    )
    progress(3, "Scoring both paths with three trained networks")
    c = model.prepare(ids, wall[-(112**2) :, 2].reshape(112, 112), gaps, inlet)
    for item, pred in zip(result["rows"], np.exp(c.mean)):
        item["prediction"] = pred.tolist()
    picks = []
    seen = []

    def observe(name, repeat=False):
        progress(
            3,
            (
                "Checking the alternate wall"
                if repeat
                else f"Paired flow test {len(picks)+1} · {name}"
            ),
        )
        w, z, b, d = shapes[name]
        if repeat:
            w = w.copy()
            w[:, 2] += d
            z = np.maximum(b[:, 2] - w[:, 2], 0)
        A, B = [compute(w, z, qs[0], side) for side in "AB"]
        record = dict(source=name, A=A, B=B)
        if repeat:
            result["repeat"] = record
        else:
            mu, _ = forecast(c, picks, seen, model.CAL)
            record["before"] = np.exp(mu[ids.index(name)]).tolist()
            result["tested"].append(record)
            picks.append(ids.index(name))
            seen.append((A["value"], B["value"]))
        return model.Record(A["value"], B["value"], [A["profile"], B["profile"]])

    try:
        selection = model.run(
            c, cap, observe, repeat={"alternate wall": lambda j: observe(j, True)}
        )
    except ArithmeticError:
        return finish("Solver requires review")
    result.update(
        choice=selection["nominal"],
        shortlist=selection["shortlist"],
        review=bool(selection["failed_checks"] or not selection["nominal"]),
        solves=selection["route_solves"],
        order=selection["priority_order"],
    )
    finish(selection["status"])


if __name__ == "__main__":
    main(
        sys.argv[1],
        Path(sys.argv[2]),
        None if len(sys.argv) < 4 else float(sys.argv[3]),
    )
