"""Isolated CPU inference on one unmarked original scan. No segmentation or prior coordinates."""

import hashlib, json, sys
from pathlib import Path

# Slicer may be translated by Rosetta. A universal Python inherits its architecture,
# but the user's scientific Python wheels on Apple silicon are native arm64.
if __name__ == "__main__" and sys.platform == "darwin":
    import os, platform, subprocess

    if platform.machine() == "x86_64" and not os.environ.get("RIMNET_ARCH_CHECKED"):
        cmd = ["/usr/bin/arch", "-arm64", sys.executable]
        if (
            subprocess.run(cmd + ["-c", "pass"], stderr=subprocess.DEVNULL).returncode
            == 0
        ):
            os.environ["RIMNET_ARCH_CHECKED"] = "1"
            os.execv(cmd[0], cmd + ["-B", *sys.argv])
here = Path(__file__).resolve().parent
resources = here.parent
# Prefer the runner's own dependencies. The development workspace also has a local nibabel install.
local = resources.parents[2] / "work" / "deps3"
if (local / "nibabel").is_dir():
    sys.path.append(str(local))
from architecture import analyze, load_scan
import torch


def run(key):
    manifest = json.loads((resources / "FullMRI" / "sources.json").read_text())
    if key not in manifest:
        raise ValueError("Unrecognized case")
    file = resources / "FullMRI" / ("pat" + str(int(key)) + "_orig.nii.gz")
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    if manifest[key] != digest:
        raise ValueError("MRI checksum mismatch")
    torch.set_num_threads(3)
    V, A = load_scan(file)
    result = analyze(V, A)
    result.update(
        case=key, source_sha256=digest, source_shape=V.shape, source_affine=A.tolist()
    )
    if result.get("conditional_shape"):
        result["conditional_shape"].pop("alternative_loops_ras_mm", None)
    return result


if __name__ == "__main__":
    key, out = sys.argv[1:]
    result = run(key)
    with open(out, "x") as f:
        json.dump(result, f, allow_nan=False)
