"""Research only. Predict from a single full-size 3D MRI in NIfTI or single-series DICOM format."""

from pathlib import Path
import numpy as np, torch, sys, json, argparse
from functools import lru_cache
from scan import load_scan, coarse, D
from focus import local, width, XYZ, W
from locator import Locator
from plane import UV
from engine import batch, prepare, net
from selective import half_step

ROOT = Path(__file__).resolve().parent
SHIFTS = np.vstack([np.zeros(3), np.eye(3), -np.eye(3)]).astype(int)


@lru_cache(None)
def load_locator(name):
    state = torch.load(ROOT / (name + ".pt"), weights_only=True, map_location="cpu")
    model = Locator()
    model.load_state_dict(state["weights"])
    return model.eval().to(memory_format=torch.channels_last_3d)


def translate(x, v):
    axes = tuple(range(x.ndim - 3, x.ndim))
    a = np.roll(x, v, axis=axes)
    for k, d in zip(axes, v):
        if d:
            sl = [slice(None)] * x.ndim
            sl[k] = slice(0, d) if d > 0 else slice(d, None)
            a[tuple(sl)] = 0
    return a


def ensemble(x, model, stride):
    shifts = SHIFTS * stride
    arr = np.stack([translate(x, v) for v in shifts])
    with torch.inference_mode():
        y = (
            model(
                torch.from_numpy(arr[:, None]).contiguous(
                    memory_format=torch.channels_last_3d
                )
            )
            .sigmoid()
            .numpy()
        )
    return np.stack([translate(p, -v) for p, v in zip(y, shifts)])


def peak(h):
    p = np.array(np.unravel_index(h.argmax(), h.shape))
    x = np.argwhere(h > max(0.0001, 0.22 * h.max()))
    if len(x) == 0:
        return p
    q = x[np.linalg.norm(x - p, axis=1) <= 5]
    return np.average(q, axis=0, weights=h[tuple(q.T)] ** 1.5)


def heart(V, A, model):
    coarse_maps = ensemble(coarse(V), model, 1).mean(0)
    P = coarse_maps[-1]
    idx = peak(P) * (np.asarray(V.shape) - 1) / (D - 1)
    C = A[:3, :3] @ idx + A[:3, 3]
    count = sum(int((g > 0.45).sum()) for g in coarse_maps[1:3])
    return C, width(count, A, V.shape), float(P.max()), count


def contact(V, A, C, side, model, capture=None):
    y = local(V, A, C, side)
    if y is None:
        return None, {}
    probs = ensemble(y, model, 4)
    LV, RV, H, B = probs.mean(0)
    if capture is not None:
        capture.append(B)
    center = peak(B)
    spread = np.median([np.linalg.norm(peak(p[3]) - center) for p in probs])
    info = dict(
        contact_peak=float(H.max()),
        center_peak=float(B.max()),
        shift_spread_mm=float(spread * side / W),
    )
    if H.max() < 0.12 or B.max() < 0.12:
        return None, info
    x = np.argwhere(H > 0.23 * H.max())
    x = x[np.linalg.norm(x - center, axis=1) < 14]
    if len(x) < 12:
        return None, info
    w = H[tuple(x.T)] ** 1.5
    c = 0.5 * center + 0.5 * np.average(x, weights=w, axis=0)
    covariance = np.cov(x.T, aweights=w, ddof=0)
    vals, Q = np.linalg.eigh(covariance)
    # An ideal filled ellipse has in-plane variances a^2/4 and b^2/4.
    # Average the two radii for the local network's circular starting chart.
    radius = float(np.sqrt(vals[1:]).sum() * side / W)
    n = Q[:, 0]
    # Resolve the arbitrary SVD sign using the predicted chamber field.
    coords = XYZ + (W - 1) / 2 - c
    near = np.exp(-np.sum(coords**2, axis=-1) / 72.0)
    grad = np.sum((near * (LV - RV))[..., None] * coords, axis=(0, 1, 2))
    if n @ grad < 0:
        n = -n
    u = Q[:, 2]
    if u[np.argmax(abs(u))] < 0:
        u = -u
    d = UV @ np.stack([u, np.cross(n, u)])
    origin = C + (c - (W - 1) / 2) * side / W
    info.update(
        radius_mm=radius,
        flatness=float(vals[0] / max(vals[1], 1e-7)),
        cube_offset=float(np.linalg.norm(c - (W - 1) / 2) / W),
    )
    return (
        dict(c=origin, d=d, n=n, r=np.full(64, radius), loop=origin + radius * d),
        info,
    )


def calculate(V, A, models):
    output = dict(
        research_only=True, requires_review=True, status="review", loop_ras_mm=None
    )
    if V.std() < 1e-6:
        return dict(output, reason="uniform_image"), {}
    C, side, strength, count = heart(V, A, models[0])
    return refine_location(V, A, C, side, strength, count, models[1])


def refine_location(V, A, C, side, strength, count, local_model):
    out = dict(
        research_only=True,
        requires_review=True,
        status="review",
        loop_ras_mm=None,
        coarse_peak=strength,
        search_width_mm=side,
    )
    if count < 8 or strength < 0.12:
        return dict(out, reason="weak_localization"), {}
    R, diagnostics = contact(V, A, C, side, local_model)
    return finish_chart(V, A, R, diagnostics, out, C)


def finish_chart(V, A, R, diagnostics, out, C):
    out.update(diagnostics)
    if R is None:
        return dict(out, reason="no_local_contact"), {}
    if (
        out["cube_offset"] > 0.39
        or out["shift_spread_mm"] > 0.8 * out["radius_mm"]
        or out["radius_mm"] < 2 * np.linalg.norm(A[:3, :3], axis=0).mean()
        or out["flatness"] > 0.88
    ):
        return dict(out, reason="unstable_localization"), {}
    return trace(V, A, R, out, C)


def trace(V, A, R, out, C):
    p, state, f = half_step(V, A, R, 12)
    out.update(correction=state)
    if state == "review":
        return dict(out, reason="plane_review"), {}
    data = prepare(np.ascontiguousarray(V), A, p)
    if data is None:
        return dict(out, reason="sampling_review"), {}
    q = batch([data], 12, "paired")[0]
    if q is None or not np.isfinite(q).all():
        return dict(out, reason="no_loop"), {}
    return dict(out, status="candidate", loop_ras_mm=q.tolist()), dict(
        center=C, circle=R["loop"], corrected_circle=p["loop"], chart=p, inputs=data
    )


def predict(path):
    V, A = load_scan(path)
    return calculate(V, A, (load_locator("coarse"), load_locator("fine")))[0]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mri", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    result = predict(args.mri)
    with args.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(result["status"], "Research use only. Review required.")
