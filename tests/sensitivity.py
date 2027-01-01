"""Check each refit against saved model coordinates and independently rank the grid."""

import csv, hashlib, io, json, sys, zipfile
from pathlib import Path
from urllib.request import urlopen
import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from backend import bridge

base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8796"


def fetch(path):
    with urlopen(base + "/api/" + path, timeout=480) as stream:
        return stream.read()


def check(k):
    live = json.loads(fetch("slicer/" + k + "/study/20"))
    assert live["index"] == 20
    u = live["uncertainty"]
    assert u["calibrated"] is False and len(u["scenarios"]) == 23
    cache = bridge.outputs(k)
    primary = json.loads((bridge.source / "Prediction" / (k + ".json")).read_text())
    saved = json.loads((bridge.source / "Scenarios" / (k + ".json")).read_text())
    assert primary["source_sha256"] == saved["digest"]
    outlines = [primary["loop_ras_mm"]] + [i["points"] for i in saved["samples"]]
    cutaways = set()
    values = []
    for i, ref in enumerate(outlines):
        folder = cache / str(i) if i else cache
        s = json.loads((folder / "study").read_text())
        assert s["index"] == i and s["rim"] == u["scenarios"][i]["rim"]
        assert s["origin"] == live["origin"] and len(s["rows"]) == 288
        rings = np.memmap(
            folder / "catalog", dtype="<f4", mode="r", shape=(288, 49, 64, 3)
        )
        assert (
            np.isfinite(rings).all()
            and (rings[:, 0] == s["rim"]).all()
            and (rings[:, -1] == s["outlet"]).all()
        )
        assert (
            len(np.unique(rings[:, ::3, ::4].round(3).reshape(288, -1), axis=0)) == 288
        )
        dist = np.linalg.norm(
            rings[0, 0] + s["origin"] - np.asarray(ref)[:, None], axis=2
        )
        assert max(dist.min(0).max(), dist.min(1).max()) < 1e-4, (
            k,
            i,
            dist.min(1).max(),
        )
        cutaways.add(hashlib.sha256((folder / "anatomy").read_bytes()).digest())
        values.append(
            [
                [
                    100 * r["outside"] / s["nSamples"],
                    r["pressure"][0],
                    r["volume"],
                    min(r["area"]),
                ]
                for r in s["rows"]
            ]
        )
    assert len(cutaways) == 23, (k, len(cutaways))
    a = np.asarray(values)
    lo, hi = a.min((0, 1)), a.max((0, 1))
    scores = [
        [
            sum(
                w * (row[j] - lo[j]) / (hi[j] - lo[j])
                for j, w in enumerate((0.5, 0.25, 0.25))
            )
            for row in rows
        ]
        for rows in values
    ]

    def ranks(vals):
        order = sorted(range(288), key=vals.__getitem__)
        return [order.index(j) + 1 for j in range(288)]

    worst = list(map(max, zip(*scores)))
    robust = ranks(worst)
    per_test = list(map(ranks, scores))
    for j, r in enumerate(u["designs"]):
        assert r["robust"] == robust[j] and r["primary"] == per_test[0][j]
        assert r["worst"] == np.argmax([sc[j] for sc in scores])
        assert np.allclose(
            r["tests"],
            [values[i][j] + [scores[i][j], per_test[i][j]] for i in range(23)],
            rtol=0,
            atol=1e-10,
        )
    with zipfile.ZipFile(io.BytesIO(fetch(f"review/{k}/3/195/20/20"))) as z:
        assert z.testzip() is None
        report = list(csv.DictReader(io.StringIO(z.read("Sensitivity.csv").decode())))
        assert len(report) == 46 and report[20]["scenario"] == live["name"]
        assert json.loads(z.read("Rim-scenarios.json"))["scenarios"] == u["scenarios"]
        for j, row in enumerate(report):
            idx = (2, 194)[j // 23]
            assert (
                int(row["robust_rank"]) == robust[idx]
                and float(row["scenario_rank"]) == per_test[j % 23][idx]
            )
        faces = np.ndarray(
            (6144, 3, 3), "<f4", z.read("A-003-passage.stl"), 96, (50, 12, 4)
        )
        pts = np.unique(faces.reshape(-1, 3), axis=0).astype(float)
        assert (
            np.linalg.norm(
                pts - (np.asarray(live["rim"]) + live["origin"])[:, None], axis=2
            )
            .min(1)
            .max()
            < 1e-4
        )
    print(
        k,
        "23 scenarios checked. Primary best",
        per_test[0].index(1) + 1,
        "robust rank",
        robust[per_test[0].index(1)],
        "robust best",
        robust.index(1) + 1,
        "primary rank",
        per_test[0][robust.index(1)],
        "max shift",
        round(max(t["delta"] for t in u["scenarios"]), 2),
    )


for k in bridge.keys:
    check(k)
