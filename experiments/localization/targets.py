"""Offline targets for training and scoring only."""

import numpy as np, sys
from pathlib import Path
from scan import load_scan
from mri import rim
from fetch_orig import TRAIN, TEST


def get_target(base, i):
    M, A = load_scan(base / f"pat{i}_orig_seg.nii.gz", True)
    idx = np.where(M > 0)
    lo = np.array([x.min() for x in idx])
    hi = np.array([x.max() + 1 for x in idx])
    T = np.eye(4)
    T[:3, 3] = lo
    return rim(M[tuple(slice(l, h) for l, h in zip(lo, hi))], A @ T)


if __name__ == "__main__":
    folder = Path(sys.argv[2])
    folder.mkdir(exist_ok=True)
    for i in TRAIN:
        t = get_target(Path(sys.argv[1]), i)
        np.savez(folder / f"{i}.npz", **(t or {}))
