"""Summaries compare refits of the same construction parameters, not identical implants."""

from functools import lru_cache
import json
import numpy as np
from . import bridge

N = 23


def path(root, i):
    if i not in range(N):
        raise ValueError("Scenario index")
    return root / str(i) if i else root


def edge_distance(a, b):
    # Directed vertex-to-segment distances, in physical coordinates.
    d = np.roll(b, -1, axis=0) - b
    v = a[:, None] - b
    f = np.clip((v * d).sum(2) / (d * d).sum(1), 0, 1)
    return np.linalg.norm(v - f[:, :, None] * d, axis=2).min(1).max()


def read(root, i):
    return json.loads((path(root, i) / "study").read_text())


@lru_cache(maxsize=5)
def summary(root):
    frames = [read(root, i) for i in range(N)]
    base = frames[0]
    pred = json.loads(
        (bridge.source / "Prediction" / (base["study"] + ".json")).read_text()
    )
    count = len(base["rows"])
    if count != 288 or any(
        s["index"] != i or s["source"] != base["source"] or len(s["rows"]) != count
        for i, s in enumerate(frames)
    ):
        raise ValueError("Incomplete stress set")
    values = np.asarray(
        [
            [
                [
                    100 * r["outside"] / s["nSamples"],
                    r["pressure"][0],
                    r["volume"],
                    min(r["area"]),
                ]
                for r in s["rows"]
            ]
            for s in frames
        ]
    )
    if not np.isfinite(values).all():
        raise ValueError("Missing stress result")
    # Fixed within-study scale for primary and alternate rankings.
    scaled = (values - values.min(axis=(0, 1))) / np.maximum(
        1e-12, np.ptp(values, axis=(0, 1))
    )
    score = 0.50 * scaled[:, :, 0] + 0.25 * scaled[:, :, 1] + 0.25 * scaled[:, :, 2]
    if not np.isfinite(score).all():
        raise ValueError("Invalid scenario score")
    rank = (
        lambda a: np.argsort(
            np.argsort(a, axis=-1, kind="stable"), axis=-1, kind="stable"
        )
        + 1
    )
    ranks = rank(score)
    worst = score.max(axis=0)
    robust = rank(worst)
    adverse = score.argmax(axis=0)
    lo, hi = values.min(axis=0), values.max(axis=0)
    scenarios = []
    initial = np.array(base["rim"])
    for i, s in enumerate(frames):
        p = np.array(s["rim"])
        scenarios.append(
            dict(
                index=i,
                name=s["name"],
                kind=s["kind"],
                area=s["area"],
                span=s["span"],
                delta=float(np.linalg.norm(np.subtract(s["start"], base["start"]))),
                tilt=float(
                    np.degrees(
                        np.arccos(
                            np.clip(abs(np.dot(s["basis"][2], base["basis"][2])), 0, 1)
                        )
                    )
                ),
                gap=float(max(edge_distance(initial, p), edge_distance(p, initial))),
                start=s["start"],
                rim=s["rim"],
                basis=s["basis"],
            )
        )
    rows = []
    for j in range(count):
        rows.append(
            dict(
                robust=int(robust[j]),
                primary=int(ranks[0, j]),
                worst=int(adverse[j]),
                maxScore=float(worst[j]),
                low=lo[j].tolist(),
                high=hi[j].tolist(),
                tests=np.column_stack(
                    (values[:, j], score[:, j], ranks[:, j])
                ).tolist(),
            )
        )
    widths = np.ptp(np.array(pred["conditional_shape"]["radius_p05_p95_mm"]), axis=1)
    return dict(
        scenarios=scenarios,
        designs=rows,
        bandWidths=widths.tolist(),
        windowStep=pred["location_stress"]["window_step_mm"],
        maxLocatorShift=pred["location_stress"]["max_movement_mm"],
        primaryBasis=base["basis"],
        calibrated=False,
        method="23 refits per parameter set. Minimize worst score across scenarios. Pool min-max scaling within study. Weights: 50% RV sample mismatch, 25% steady viscous loss, 25% volume. No probability weights.",
        columns=[
            "outside_RV_percent",
            "loss_per_mL_s",
            "volume_mL",
            "min_area_mm2",
            "score",
            "rank",
        ],
    )


def study(root, i):
    s = read(root, i)
    s["uncertainty"] = summary(root)
    return s
