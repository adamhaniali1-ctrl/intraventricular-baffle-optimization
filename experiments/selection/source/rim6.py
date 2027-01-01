"""One transform per study. No alternate outline is recentered, resized or fit anew."""

import os, sys, csv, json
import numpy as np
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
sys.path.insert(0, str(root / "base"))
from geometry import cases, wall, field, lift, sample, certify, csvwrite, extents
from flatten import crosses
from selection import read, qualified
from functools import lru_cache

studies = ["000", "025", "034", "035"]


def parse(p, s, key):
    if (
        p["case"] != key
        or s["case"] != key
        or p["source_sha256"] != s["digest"]
        or len(s["digest"]) != 64
        or p["status"] != "candidate"
        or not p["requires_review"]
    ):
        raise ValueError("unmatched inputs or unavailable prediction")
    items = [dict(name="Primary", kind="primary", points=p["loop_ras_mm"])] + s[
        "samples"
    ]
    if [a["kind"] for a in items] != ["primary"] + ["shape"] * 16 + [
        "window"
    ] * 6 or len(set(a["name"] for a in items)) != 23:
        raise ValueError("incomplete scenario set")
    loops = np.array([a["points"] for a in items], float)
    if loops.shape != (23, 64, 3) or not np.isfinite(loops).all():
        raise ValueError("invalid contours")
    # Use one anatomical prediction frame. The four local surfaces have artificial ports.
    core = p["conditional_shape"]
    c = np.asarray(core["center_ras_mm"])
    d = np.asarray(core["direction_vectors"])
    if (
        d.shape != (64, 3)
        or c.shape != (3,)
        or not np.isfinite(d).all()
        or not np.isfinite(c).all()
    ):
        raise ValueError("invalid frame")
    frame = np.array([d[0], d[16], np.cross(d[0], d[16])])
    if not np.allclose(frame @ frame.T, np.eye(3), atol=1e-5):
        raise ValueError("invalid primary axes")
    z = (loops - c) @ frame.T
    vec = np.cross(z, np.roll(z, -1, axis=1)).sum(1) / 2
    area = np.linalg.norm(vec, axis=1)
    if area.min() <= 1.0e-6 or np.max(abs(z[0, :, 2])) > 1e-4:
        raise ValueError("invalid plane or area")
    units = np.sqrt(area[0] / 9)
    if any(crosses(a[:, :2]) for a in z):
        raise ValueError("ambiguous projected rim")
    metrics = []
    for i, a in enumerate(items):
        metrics.append(
            dict(
                key=key,
                index=i,
                name=a["name"],
                kind=a["kind"],
                area_mm2=area[i],
                centroid_shift_mm=np.linalg.norm(loops[i].mean(0) - loops[0].mean(0)),
                normal_mm=abs(z[i, :, 2]).max(),
                tilt_deg=np.degrees(np.arccos(np.clip(abs(vec[i, 2]) / area[i], 0, 1))),
                normal_relative=abs(z[i, :, 2]).max() / units,
                scale_mm_per_fixture_unit=units,
            )
        )
    return z / units, metrics


@lru_cache(None)
def data(key):
    return parse(
        json.load(open("Prediction/" + key + ".json")),
        json.load(open("Scenarios/" + key + ".json")),
        key,
    )


def mapped(key, angle=0):
    q = data(key)[0]
    a = np.radians(angle)
    co, si = np.cos(a), np.sin(a)
    return q @ np.array([[co, si, 0], [-si, co, 0], [0, 0, 1]]) + [3, 7, 0]


def knots(q):
    # Each boundary and each rail is piecewise linear. Split at all station crossings.
    a = q
    b = np.roll(q, -1, axis=0)
    d = b - a
    x = np.arange(15)[None, :]
    t = (x - a[:, 0, None]) / np.where(
        abs(d[:, 0, None]) < 1.0e-14, np.inf, d[:, 0, None]
    )
    i, j = np.where((t > 0) & (t < 1))
    return np.vstack([q, a[i] + d[i] * t[i, j, None]])


def margins(s, q):
    x, y, h = knots(q).T
    l, r, _ = extents(s, x)
    gap = np.minimum.reduce([x, 14 - x, y - l, r - y])
    return np.min(gap), np.min(gap - abs(h))


def old(key):
    return [a for a in csv.DictReader(open("base/shortlist.csv")) if a["key"] == key]


@lru_cache(None)
def plans(key):
    return cases(key)


def inside(x, y, q):
    a = q[:, :2]
    b = np.roll(a, -1, axis=0)
    m = np.zeros_like(x, dtype=bool)
    for (x1, y1), (x2, y2) in zip(a, b):
        if y1 == y2:
            continue
        m ^= ((y1 > y) != (y2 > y)) & (x < x1 + (x2 - x1) * (y - y1) / (y2 - y1))
    return m


if __name__ == "__main__":
    for k in studies:
        q = mapped(k)
        print(k, q.min((0, 1)), q.max((0, 1)))
        print(
            [
                (
                    r["id"],
                    np.round(
                        np.min([margins(plans(k)[r["id"]], t) for t in q], 0), 3
                    ).tolist(),
                )
                for r in old(k)
            ][:7]
        )
        for i, r in enumerate(data(k)[1]):
            if i > 16:
                print(
                    r["name"],
                    round(r["tilt_deg"], 1),
                    round(r["centroid_shift_mm"], 2),
                    round(r["normal_relative"], 2),
                )
