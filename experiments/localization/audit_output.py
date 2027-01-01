"""Compare internal spread against proxy errors without using the masks during inference."""

import numpy as np, csv, json, sys
from pathlib import Path
from fetch_orig import TEST
from scan import load_scan
from architecture import analyze
from mri import dist


def run(base):
    with open("paired_results.csv") as f:
        refs = {(int(r["id"]), r["model"]): r for r in csv.DictReader(f)}
    with open("output_checks.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id model status shift_mm median_90_width_mm mean_draw_to_map_mm curve_delta_rms_mm proxy_error_mm".split()
        )
        for i in TEST:
            V, A = load_scan(base / f"pat{i}_orig.nii.gz")
            for mode in ["fine", "paired_agree"]:
                out = analyze(V, A, mode, True)
                json.dumps(out, allow_nan=False)
                ref = refs[i, mode]
                assert ref["status"] == out["status"] and out["requires_review"]
                loc = width = spread = rms = None
                if out["status"] == "candidate":
                    loc = out["location_stress"]["max_movement_mm"]
                    if loc is None:
                        assert not ref["max_movement_mm"]
                    else:
                        assert np.isclose(loc, float(ref["max_movement_mm"]))
                    loop = np.array(out["loop_ras_mm"])
                    alt = out["conditional_shape"]
                    width = np.median(np.diff(alt["radius_p05_p95_mm"], axis=1))
                    paths = np.array(alt["alternative_loops_ras_mm"])
                    assert paths.shape == (16, 64, 3) and loop.shape == (64, 3)
                    spread = np.mean([dist(q, loop)[0] for q in paths])
                    curve = out["experimental_only_curved_ras_mm"]
                    if curve is not None:
                        rms = np.sqrt(np.mean(np.sum((loop - curve) ** 2, axis=1)))
                else:
                    assert all(
                        out[k] is None
                        for k in ("loop_ras_mm", "conditional_shape", "location_stress")
                    )
                w.writerow(
                    [i, mode, out["status"], loc, width, spread, rms, ref["rim_mm"]]
                )
                print(i, mode, out["status"], flush=True)
            del V


if __name__ == "__main__":
    run(Path(sys.argv[1]))
