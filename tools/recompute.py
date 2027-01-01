"""Reproduce the shape and localization stress set from the earlier MRI-only module."""

from pathlib import Path
import sys, hashlib, json
import numpy as np

root = Path(__file__).resolve().parents[1]
src = (
    Path(sys.argv[1]).resolve()
    if len(sys.argv) > 1
    else root.parent / "VSD-Planning/Module/Resources"
)
sys.path[:0] = [str(src / "RimNet"), str(root / "vendor")]
from automatic import calculate, load_locator, refine_location, SHIFTS, heart
from uncertainty import describe
from scan import load_scan
import torch

torch.set_num_threads(3)
coarse, fine = load_locator("coarse"), load_locator("fine")
for k in ("034", "000", "025", "035"):
    path = src / "FullMRI" / ("pat" + str(int(k)) + "_orig.nii.gz")
    ref = json.loads((root / "engine/Prediction" / (k + ".json")).read_text())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == ref["source_sha256"]
    V, A = load_scan(path)
    out, d = calculate(V, A, (coarse, fine))
    loop = np.array(out["loop_ras_mm"])
    assert np.allclose(loop, ref["loop_ras_mm"], rtol=0, atol=1e-4)
    shape = describe(d["inputs"], loop)
    assert np.allclose(
        shape["radius_p05_p95_mm"],
        ref["conditional_shape"]["radius_p05_p95_mm"],
        atol=1e-4,
    )
    points = [
        dict(name="Shape %02d" % (i + 1), kind="shape", points=pts)
        for i, pts in enumerate(shape["alternative_loops_ras_mm"])
    ]
    C, w, s, count = heart(V, A, coarse)
    for sign, v in zip(ref["location_stress"]["shift_order"], SHIFTS[1:]):
        alt, _ = refine_location(V, A, C + v * w / 12, w, s, count, fine)
        points.append(
            dict(
                name="Window " + sign,
                kind="window",
                points=alt["loop_ras_mm"],
                reason=alt.get("reason"),
            )
        )
    print(k, len(points), [r["reason"] for r in points[-6:]], flush=True)
    (root / "engine/Scenarios" / (k + ".json")).write_text(
        json.dumps(dict(case=k, digest=digest, samples=points), allow_nan=False)
    )
