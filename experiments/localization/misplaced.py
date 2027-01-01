"""Training-only far crops. Require the entire projected contact to be outside the crop."""

import numpy as np, sys
from pathlib import Path
from focus import cube, W
from scan import load_scan
from fetch_orig import TRAIN


def build(base, fields, targets, dest):
    dest.mkdir(exist_ok=True)
    for i in TRAIN:
        f = f"{i}.npz"
        with np.load(fields / f) as q, np.load(targets / f) as t:
            if not t.files:
                continue
            side = float(q["side"])
            V, A = load_scan(base / f"pat{i}_orig.nii.gz")
            M, B = load_scan(base / f"pat{i}_orig_seg.nii.gz", True)
            rows = []
            for v in np.vstack((np.eye(3), -np.eye(3))):
                shift = side * 0.55 + np.max((t["loop"] - t["c"]) @ v)
                c = t["c"] + v * shift
                x = cube(V, A, c, side)
                m = cube(M, B, c, side, 0)
                if x.std() > 1e-6 and np.count_nonzero(m) > 100:
                    rows.append(np.stack([x, m == 1, m == 2]).astype("f"))
            if rows:
                np.save(dest / f"{i}.npy", np.stack(rows))
            print(i, len(rows), flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
