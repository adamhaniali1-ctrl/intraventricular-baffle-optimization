from scan import load_scan, coarse, grid, D
from fetch_orig import TRAIN
from pathlib import Path
from scipy.ndimage import map_coordinates
import numpy as np, sys, time


def target(M):
    from mri import rim

    idx = np.where(M > 0)
    lo = np.array([x.min() for x in idx])
    hi = np.array([x.max() + 1 for x in idx])
    sub = M[tuple(slice(a, b) for a, b in zip(lo, hi))]
    target = rim(sub, np.eye(4))
    # Heatmap width is in grid units. Missing contacts remain all zero.
    out = np.zeros((4, *D), dtype="f")
    small = map_coordinates(M, grid(M), order=0, mode="nearest")
    out[0] = small > 0
    out[1] = small == 1
    out[2] = small == 2
    if target is not None:
        delta = (
            (grid(M) - (target["c"] + lo)[:, None, None, None])
            * (D - 1)[:, None, None, None]
            / (np.array(M.shape) - 1)[:, None, None, None]
        )
        out[3] = np.exp(-(delta**2).sum(0) / (2 * 1.55**2))
    return out


def process(base, dest, watch=False):
    dest.mkdir(exist_ok=True)
    while True:
        todo = []
        for i in TRAIN:
            p = dest / f"{i}.npz"
            if p.exists():
                continue
            image = base / f"pat{i}_orig.nii.gz"
            mask = base / f"pat{i}_orig_seg.nii.gz"
            if not (image.exists() and mask.exists()):
                todo.append(i)
                continue
            V, A = load_scan(image)
            x = coarse(V)
            shape = V.shape
            del V
            M, B = load_scan(mask, True)
            assert np.allclose(A, B) and M.shape == shape
            y = target(M)
            del M
            with open(dest / "cache.tmp", "wb") as f:
                np.savez(f, x=x, y=y)
            (dest / "cache.tmp").replace(p)
            print(i, shape, round(float(y[3].max()), 2), flush=True)
        if not todo or not watch or (dest / "done").exists():
            break
        time.sleep(3)


if __name__ == "__main__":
    process(Path(sys.argv[1]), Path(sys.argv[2]), "--watch" in sys.argv)
