"""MRI-only endpoints with shared scale, orientation and downstream contour solver."""

from pathlib import Path
import torch, numpy as np
from scipy.spatial import cKDTree
from automatic import heart, contact, trace, SHIFTS, load_locator
from mri import dense
from locator import Locator
from focus import W


def make_pair(V, A, center, r, d, global_info, centers, mid=False):
    w, strength, count = global_info
    weak = count < 8 or strength < 0.12
    gate = "weak_localization" if weak else ""
    if r is None:
        return dict(gate=gate or "no_local_contact", items={})
    rad = d["radius_mm"]
    if not gate and (
        d["cube_offset"] > 0.39
        or d["shift_spread_mm"] > 0.8 * rad
        or rad < 2 * np.linalg.norm(A[:3, :3], axis=0).mean()
        or d["flatness"] > 0.88
    ):
        gate = "unstable_localization"
    result = dict(gate=gate, items={})
    for name, b in [("anchor", 0.0), ("local", 1.0)] + ([("half", 0.5)] if mid else []):
        c = center + b * (r["c"] - center)
        chart = dict(r, c=c, loop=r["loop"] + (c - r["c"]))
        out, detail = trace(
            V, A, chart, dict(status="review", loop_ras_mm=None), center
        )
        if out["status"] != "candidate":
            continue
        loop = np.asarray(out["loop_ras_mm"])
        if not np.isfinite(loop).all():
            continue
        p = detail["chart"]
        # Treat unavailable neighboring windows as missing support.
        sep = np.array([np.linalg.norm(u - c) for u in centers])
        stability = float(np.exp(-0.5 * (sep / max(rad, 1e-4)) ** 2).sum() / 7.0)
        a = np.array(
            [
                strength,
                d["center_peak"],
                d["contact_peak"],
                d["flatness"],
                d["shift_spread_mm"] / rad,
                stability,
                np.linalg.norm(c - center) / rad,
                np.linalg.norm(c - r["c"]) / rad,
            ],
            dtype="f",
        )
        _, img, xyz = detail["inputs"]
        dr = np.linalg.norm(xyz[0, 1] - xyz[0, 0])
        k = np.rint(np.linalg.norm(loop - p["c"], axis=1) / dr).astype(int)
        assert np.allclose(loop, xyz[np.arange(64), k])
        # Evaluate all 64 spokes at the traced boundary on each of the five planes.
        lo, hi = np.percentile(img, [5, 95])
        val = np.clip((img - lo) / max(float(hi - lo), 1e-6), -0.25, 1.25)

        def get(bins):
            return val[
                :, np.arange(64)[:, None], np.clip(k[:, None] + np.array(bins), 0, 47)
            ].mean(-1)

        inside = get([-5, -4, -3, -2])
        outside = get([2, 3, 4, 5])
        grad = inside - outside
        arcs = np.column_stack(
            [
                inside[2],
                outside[2],
                grad[2],
                grad.mean(0),
                grad.std(0),
                np.abs(grad[:2] - grad[-1:2:-1]).mean(0),
            ]
        )
        result["items"][name] = dict(
            loop=loop,
            meta=a,
            arcs=arcs.astype("f"),
            scale=rad,
            stability=stability,
            detail=detail,
            action=out["correction"],
        )
    for name, it in result["items"].items():
        other = result["items"].get({"anchor": "local", "local": "anchor"}.get(name))
        if other is None:
            wt = np.ones(64)
        else:
            # Closest arc, not index-to-index. Each trace can undergo a different tilt.
            delta = cKDTree(dense(other["loop"])).query(it["loop"])[0]
            wt = 0.2 + np.minimum(1.0, delta / it["scale"])
        it["weights"] = (wt / wt.mean()).astype("f")
    return result


def generate(V, A, models, augment=False, mid=False):
    if V.std() < 1.0e-6:
        return [dict(gate="uniform_image", items={})]
    c, w, h, n = heart(V, A, models[0])
    candidates = [contact(V, A, c + v * w / 12, w, models[1]) for v in SHIFTS]
    centers = [r["c"] for r, d in candidates if r is not None]
    V = np.ascontiguousarray(V)
    return [
        make_pair(V, A, c, r, d, (w, h, n), centers, mid=mid and j == 0)
        for j, (r, d) in enumerate(candidates if augment else candidates[:1])
    ]


def vectorize(pair):
    items = pair["items"]

    def arr(k, shape):
        return np.stack(
            [
                items[name][k] if name in items else np.zeros(shape, dtype="f")
                for name in ("anchor", "local")
            ]
        )

    return dict(
        meta=arr("meta", 8),
        arcs=arr("arcs", (64, 6)),
        weights=arr("weights", 64),
        valid=np.array([name in items for name in ("anchor", "local")]),
    )
