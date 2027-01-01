"""Inference on the full MRI, separate from the planner's cropped reference labels."""

import sys, json, hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path[:0] = [str(BASE / "rim"), str(BASE / "finalrim"), str(BASE.parent / "vendor")]
import numpy as np
import torch
from automatic import calculate, load_locator, refine_location, SHIFTS, heart
from uncertainty import describe
from scan import load_scan
from check_volume import check


def stage(key):
    path = BASE / "scans" / f"pat{int(key)}_orig.nii.gz"
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    expected = json.loads((BASE.parent / "engine/FullMRI/sources.json").read_text())[
        key
    ]
    if digest != expected:
        raise ValueError("MRI identity mismatch")
    torch.set_num_threads(2)
    print("1|Testing the untrained final network on the MRI", flush=True)
    diagnostic = check(path)
    if diagnostic["released_rim"] is not None:
        raise ValueError("Untrained output blocked")
    print("1|Locating the opening with the trained baseline", flush=True)
    V, A = load_scan(path)
    coarse, fine = load_locator("coarse"), load_locator("fine")
    out, d = calculate(V, A, (coarse, fine))
    if out["status"] != "candidate":
        raise ValueError("RimNet requires review")
    loop = np.array(out["loop_ras_mm"])
    shape = describe(d["inputs"], loop)
    points = [
        dict(name="Shape %02d" % (i + 1), kind="shape", points=pts)
        for i, pts in enumerate(shape["alternative_loops_ras_mm"])
    ]
    C, w, s, count = heart(V, A, coarse)
    for sign, v in zip(["+R", "+A", "+S", "-R", "-A", "-S"], SHIFTS[1:]):
        alt, _ = refine_location(V, A, C + v * w / 12, w, s, count, fine)
        if alt.get("loop_ras_mm") is None:
            raise ValueError("Missing alternate rim")
        points.append(
            dict(name="Window " + sign, kind="window", points=alt["loop_ras_mm"])
        )
    # Existing Slicer study views are linked only if their geometry agrees.
    saved = BASE.parent / "engine"
    old = json.loads((saved / "Prediction" / (key + ".json")).read_text())
    alts = json.loads((saved / "Scenarios" / (key + ".json")).read_text())
    same = np.allclose(
        [out["loop_ras_mm"]] + [p["points"] for p in points],
        [old["loop_ras_mm"]] + [p["points"] for p in alts["samples"]],
        atol=1e-4,
        rtol=0,
    )
    return dict(
        prediction=dict(
            out,
            case=key,
            requires_review=True,
            source_sha256=digest,
            conditional_shape=shape,
        ),
        scenarios=dict(case=key, digest=digest, samples=points),
        consistent=bool(same),
        diagnostic=diagnostic,
    )


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(json.dumps(stage(sys.argv[1]), allow_nan=False))
