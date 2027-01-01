"""Experimental one-stage search. Accept a whole MRI only."""

from functools import lru_cache
from pathlib import Path
import argparse, json, torch, numpy as np
from direct import Direct, MODES
from automatic import peak, translate, trace, SHIFTS
from scan import load_scan, coarse, D
from plane import UV
from fit_direct import SEEDS
from fetch_orig import TRAIN, TEST


@lru_cache(None)
def model(name, seed):
    state = torch.load(
        Path(__file__).with_name(f"{name}_{seed}.pt"),
        weights_only=True,
        map_location="cpu",
    )
    assert (
        state["mode"] == name
        and state["seed"] == seed
        and sorted(state["ids"]) == TRAIN
        and not set(TRAIN) & set(TEST)
    )
    m = Direct(name)
    m.load_state_dict(state["weights"])
    return m.eval().to(memory_format=torch.channels_last_3d)


def unproject(q, T):
    # Recover a world-space plane from the principal eigenvector of a predicted dyad.
    H = np.zeros((3, 3))
    H[np.triu_indices(3)] = q[:6]
    H = H + np.triu(H, 1).T
    vals, Q = np.linalg.eigh(H)
    n = np.linalg.solve(T.T, Q[:, -1])
    n /= np.linalg.norm(n)
    radius = 1.6 * np.cbrt(abs(np.linalg.det(T))) * np.exp(np.clip(float(q[6]), -3, 3))
    return n, float(radius), float(vals[-1] - vals[-2])


@torch.no_grad()
def locate(x, A, shape, net):
    X = torch.from_numpy(np.stack([translate(x, v) for v in SHIFTS])[:, None])
    raw, g = net(X.contiguous(memory_format=torch.channels_last_3d))
    pred = np.stack([translate(p, -v) for p, v in zip(raw.sigmoid().numpy(), SHIFTS)])
    maps = pred.mean(0)
    idx = peak(maps[3])
    T = A[:3, :3] @ np.diag((np.array(shape) - 1) / (D - 1))
    center = T @ idx + A[:3, 3]
    # Pool over a soft region at the selected mode. No reference crop is used.
    grid = np.moveaxis(np.indices(tuple(D)), 0, -1)
    weight = np.exp(-(((grid - idx) ** 2).sum(-1)) / (2 * 1.55**2))
    w = torch.from_numpy(np.stack([translate(weight, v) for v in SHIFTS])[:, None])
    w = torch.nn.functional.avg_pool3d(w, 2)
    q = ((g * w).sum((2, 3, 4)) / w.sum((2, 3, 4))).mean(0).numpy()
    n, r, gap = unproject(q, T)
    offset = np.einsum("ij,...j->...i", T, grid - idx)
    near = np.exp(-((grid - idx) ** 2).sum(-1) / 18.0)
    grad = np.sum(offset * ((maps[1] - maps[2]) * near)[..., None], axis=(0, 1, 2))
    if n @ grad < 0:
        n = -n
    u = np.eye(3)[abs(n).argmin()]
    u -= n * (u @ n)
    u /= np.linalg.norm(u)
    dirs = UV @ np.stack([u, np.cross(n, u)])
    chart = dict(c=center, d=dirs, n=n, r=np.full(64, r), loop=center + r * dirs)
    spread = float(np.median([np.linalg.norm(T @ (peak(h[3]) - idx)) for h in pred]))
    info = dict(
        center_peak=float(maps[3].max()),
        size_voxels=int((maps[1:3] > 0.45).sum()),
        radius_mm=r,
        shift_spread_mm=spread,
        normal_eigengap=gap,
    )
    return chart, info


def evaluate(V, A, name, seed, x=None):
    out = dict(
        status="review",
        loop_ras_mm=None,
        requires_review=True,
        research_only=True,
        locator=name,
        seed=seed,
    )
    if x is None:
        if V.std() < 1e-6:
            return dict(out, reason="uniform_image"), None
        x = coarse(V)
    chart, info = locate(x, A, V.shape, model(name, seed))
    out.update(info)
    if info["size_voxels"] < 8 or info["center_peak"] < 0.12:
        return dict(out, reason="weak_localization"), chart
    if (
        info["shift_spread_mm"] > 0.8 * info["radius_mm"]
        or info["radius_mm"] < 2 * np.linalg.norm(A[:3, :3], axis=0).mean()
        or info["normal_eigengap"] < 1e-6
    ):
        return dict(out, reason="unstable_localization"), chart
    return trace(V, A, chart, out, chart["c"])[0], chart


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mri", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--model", choices=MODES, required=True)
    cli.add_argument("--seed", type=int, choices=SEEDS, required=True)
    a = cli.parse_args()
    result = evaluate(*load_scan(a.mri), a.model, a.seed)[0]
    with a.output.open("x") as f:
        json.dump(result, f, allow_nan=False, indent=2)
    print(result["status"], "Experimental. Review required.")
