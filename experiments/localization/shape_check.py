"""Offline training masks only. Boundary includes possible holes and voxel stair steps."""

import numpy as np, csv, sys
from pathlib import Path
from mri import rim
from scan import load_scan
from fetch_orig import TRAIN


def run(base):
    with open("boundary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id vertices rms_mm p95_mm mean_spacing_mm".split())
        for i in TRAIN:
            M, A = load_scan(base / f"pat{i}_orig_seg.nii.gz", True)
            idx = np.where(M > 0)
            lo = [x.min() for x in idx]
            T = np.eye(4)
            T[:3, 3] = lo
            v = rim(
                M[tuple(slice(l, x.max() + 1) for l, x in zip(lo, idx))],
                A @ T,
                boundary=True,
            )
            del M
            if v is None or len(v) < 3:
                continue
            q = v - v.mean(0)
            n = np.linalg.svd(q, full_matrices=False)[2][-1]
            h = np.einsum("ij,j->i", q, n)
            assert np.isfinite(h).all()
            w.writerow(
                [
                    i,
                    len(v),
                    np.sqrt(np.mean(h * h)),
                    np.percentile(abs(h), 95),
                    np.linalg.norm(A[:3, :3], axis=0).mean(),
                ]
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
