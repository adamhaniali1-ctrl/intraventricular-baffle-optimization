"""Standalone research interface. A callback performs each charged, paired simulation.
This module never reads target arrays or the archived answers in order to select."""

from dataclasses import dataclass
from benchmark import Candidates, search, forward, ROOT, np, json, torch, tensorize

CONFIG = json.loads((ROOT / "frozen.json").read_text())
MODEL, LEVEL, POLICY, CAL, ALARM, FIRST = CONFIG["settings"]


@dataclass
class Record:
    A: float
    B: float
    shares: object = None

    def __post_init__(self):
        if min(self.A, self.B) <= 0 or not np.isfinite([self.A, self.B]).all():
            raise ValueError("invalid pressure")
        if self.shares is not None:
            x = np.asarray(self.shares)
            if (
                x.shape != (2, 14)
                or np.any(x < 0)
                or not np.isfinite(x).all()
                or not np.allclose(x.sum(1), 1)
            ):
                raise ValueError("invalid normalized profiles")


def prepare(ids, wall, gaps, inlet):
    """Inputs are 112 x 112 normalized height charts, not MRI or whole hearts."""
    if len(ids) < 5 or len(ids) != len(gaps) or len(set(ids)) != len(ids):
        raise ValueError("need at least five unique IDs")
    if not all(isinstance(i, str) and i for i in ids):
        raise ValueError("provide string IDs")
    wall = np.asarray(wall, dtype=float)
    inlet = np.asarray(inlet, dtype=bool)
    raw = [tensorize(wall, np.asarray(h, dtype=float), inlet) for h in gaps]
    X, grid, energy, prior, room = zip(*raw)
    from geometry import batch

    features = (
        *batch(X),
        *[
            torch.tensor(np.asarray(v), dtype=torch.float32)
            for v in [grid, energy, prior, room]
        ],
    )
    arr, _ = forward(features, MODEL, LEVEL)
    return Candidates(list(ids), features[-1].numpy(), arr, features[3].numpy())


def run(c, cap, simulate, *, max_nominal=5, repeat=None):
    """simulate(id) -> Record. Each optional repeat[name](id) -> Record.
    Only fixed-cap nominal and scenario comparisons are performed. A change of
    flow conditions requires separate limits and is outside this entry point."""
    if max_nominal not in [4, 5]:
        raise ValueError("budget must be 4 or 5")
    if not np.isfinite(cap) or cap <= 0:
        raise ValueError("invalid cap")
    measured = {}

    def observe(i):
        key = c.ids[i]
        if key in measured:
            raise RuntimeError("repeated observation")
        r = simulate(key)
        if not isinstance(r, Record):
            raise TypeError("callback must supply a checked Record")
        measured[key] = r
        return r.A, r.B

    method = POLICY if max_nominal == 5 else ("ei" if POLICY == "gain1" else "four")
    t = search(c, cap, observe, method, CAL, ALARM, FIRST)
    chosen = c.ids[t.selected] if t.selected is not None else None
    ordered = sorted(
        (k for k, z in measured.items() if z.B <= cap), key=lambda k: measured[k].A
    )
    near = [
        i
        for i in ordered
        if measured[i].A <= measured[chosen].A * (1 + CONFIG["shortlist_fraction"])
    ]
    checks = {}
    flags = []
    if chosen is not None:
        for name, fn in (repeat or {}).items():
            z = fn(chosen)
            if not isinstance(z, Record):
                raise TypeError("repeat must supply a checked Record")
            checks[name] = z
            if z.B > cap:
                flags.append(name)
    status = (
        "no qualifying test"
        if chosen is None
        else (
            "repeat exceeded B limit"
            if flags
            else "B limit met in supplied repeats only" if checks else "nominal only"
        )
    )
    return dict(
        nominal=chosen,
        shortlist=near,
        priority_order=ordered,
        measured=measured,
        cap=cap,
        status=status,
        checks=checks,
        failed_checks=flags,
        nominal_pairs=len(measured),
        repeat_pairs=len(checks),
        route_solves=2 * (len(measured) + len(checks)),
    )
