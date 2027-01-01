"""Run with the separate PyTorch interpreter. No Slicer process is needed."""

import sys, json, numpy as np
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "Module" / "Resources"
sys.path.insert(0, str(root / "RimNet"))
from run_case import run, load_scan

for info in json.loads((root / "Cases/index.json").read_text()):
    key = info["key"]
    stored = json.loads((root / "Prediction" / (key + ".json")).read_text())
    actual = run(key)
    assert actual["case"] == key and actual["source_sha256"] == stored["source_sha256"]
    assert actual["status"] == stored["status"] == "candidate"
    assert np.allclose(actual["loop_ras_mm"], stored["loop_ras_mm"], atol=1e-4, rtol=0)
    assert np.allclose(
        actual["conditional_shape"]["radius_p05_p95_mm"],
        stored["conditional_shape"]["radius_p05_p95_mm"],
        atol=1e-4,
    )
    full, A = load_scan(root / "FullMRI" / ("pat" + str(int(key)) + "_orig.nii.gz"))
    start = np.linalg.solve(A[:3, :3], np.array(info["origin"]) - A[:3, 3])
    assert np.allclose(A[:3, :3], np.diag(info["spacing"]), atol=1e-6)
    assert np.max(abs(start - np.round(start))) < 0.001
    slices = tuple(
        slice(i, i + n) for i, n in zip(np.round(start).astype(int), info["shape"])
    )
    with np.load(root / "Cases" / (key + ".npz")) as src:
        assert np.array_equal(src["scan"], full[slices])
    print(key, "whole MRI, predicted loop, ranges, voxel alignment passed", flush=True)
    del full
