"""Load geometry separately from scored targets. The locked external walls are never training rows."""

from pathlib import Path
import sys, json, csv
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "s4"))
from geometry import encode, batch, inside, x, y
from signals import fields, setup
from model import torch

torch.set_num_threads(1)
trainids = list(range(1, 11))
dev = list(range(11, 21))
test = [21, 22, 23, 24, 26, 27, 28, 29, 30, 31]
rep = [32, 33] + list(range(36, 46))
allids = trainids + dev + test + rep


def write(name, rows):
    with open(name, "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def read(name):
    with open(name) as f:
        return list(csv.DictReader(f))


def maps(k):
    label = "7" if k <= 10 else "8" if k <= 20 else "_final" if k < 32 else "_rep"
    return dict(np.load(ROOT / f"source/maps{label}/{k:03}.npz"))


def tensorize(w, h, inlet):
    raw = (w, h, inlet)
    X = encode(*raw)
    R, G = fields(*setup(*raw))
    # Grid nodal energy by axial station for each passage.
    energy = np.stack([G[0].sum(1), G[1].sum(0)]).reshape(2, 28, 2).sum(2)
    # Local 3-D prior: squared cumulative flux over squared area, with a
    # noncircularity correction proportional to wetted perimeter squared / area.
    pieces = []
    for gap, flux in [
        (h, inlet / inlet.sum() - ((abs(x - 11) < 1.5) & (abs(y - 7) < 1.5)) / 576),
        ((6 - h).T, None),
    ]:
        ratio = 1.0
        if flux is not None:
            dq = flux.sum(1)
            ratio = (np.cumsum(dq) - 0.5 * dq) ** 2
        area = gap.sum(1) / 8
        perimeter = (
            (gap > 1e-9).sum(1) / 8
            + np.hypot(1 / 8, np.diff(gap, axis=1)).sum(1)
            - ((gap[:, 1:] + gap[:, :-1]) < 1e-9).sum(1) / 8
            + gap[:, 0]
            + gap[:, -1]
        )
        shape = np.maximum(1, perimeter**2 / (4 * np.pi * np.maximum(area, 0.01)))
        pieces.append(
            (ratio * shape / np.maximum(area, 0.01) ** 2).reshape(28, 4).sum(1)
        )
    approx = np.stack(pieces)
    approx /= approx.sum(1, keepdims=True)
    return X, R, energy, approx, 84 - h.sum(0).max() / 8


def cache(k):
    g = maps(k)
    H = lambda z: z[-(112**2) :].reshape(112, 112)
    a = H(g["wall"][:, 2])
    port = inside(x, y, g["inlet"][:, :2])
    assert port.any() and ((abs(x - 11) < 1.5) & (abs(y - 7) < 1.5)).sum() == 576
    records = [tensorize(a, H(z), port) for z in g["gap"]]
    X, R, E, P, room = zip(*records)
    X = batch(X)
    out = {n: t.numpy() for n, t in zip(["x", "mask", "V", "p"], X)}
    for m, z in [("grid", R), ("energy", E), ("approx", P), ("room", room)]:
        out[m] = np.array(z)
    assert all(np.isfinite(z).all() for z in out.values())
    np.savez_compressed(f"features/{k:03}.npz", **out)


def features(k, idx=None):
    with np.load(ROOT / f"features/{k:03}.npz") as d:
        return tuple(
            torch.as_tensor(
                d[name] if idx is None else d[name][idx],
                dtype=torch.bool if name == "mask" else torch.float32,
            )
            for name in ["x", "mask", "V", "p", "grid", "energy", "approx", "room"]
        )


def target(k, j, s, mode=None):
    if mode is None:
        mode = (
            "rep"
            if k >= 32
            else "test" if k > 20 else ("runs7" if k <= 10 else "runs8")
        )
    sub = mode if mode.startswith("runs") else "outputs_final/" + mode
    path = ROOT / f"source/{sub}/{k:03}-{j:02}-{s}.json"
    z = json.loads(path.read_text())
    assert (z["study"], z["slot"], z["side"]) == (f"{k:03}", j, s)
    assert (
        z["passed"]
        and z["steps"] > 0
        and z["value"] > 0
        and z["mach"] < 0.15
        and abs(z["flux_err"]) < 0.001
        and z["discard"] < 0.01
    ), path
    return z


def outcomes(k, idx=range(24), mode=None):
    return np.array([[target(k, j, s, mode)["value"] for s in "AB"] for j in idx])


def local(k, idx):
    mode = "local" if k <= 20 else "test" if k < 32 else "rep"
    assert np.allclose(outcomes(k, idx, mode), outcomes(k, idx), rtol=1.0e-5)
    return np.array([[target(k, j, s, mode)["profile"] for s in "AB"] for j in idx])


if __name__ == "__main__":
    Path("features").mkdir(exist_ok=True)
    for k in allids:
        cache(k)
        print(k, flush=True)
