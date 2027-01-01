from focus import cube, width, local, XYZ, W
from scan import load_scan
from fetch_orig import TRAIN
from pathlib import Path
from mri import rim
import numpy as np, time, sys


def build(base, cache, folder, watch):
    folder.mkdir(exist_ok=True)
    while True:
        todo = []
        for i in TRAIN:
            p = folder / f"{i}.npz"
            skip = folder / f"{i}.skip"
            if p.exists() or skip.exists():
                continue
            if not (cache / f"{i}.npz").exists():
                todo.append(i)
                continue
            M, A = load_scan(base / f"pat{i}_orig_seg.nii.gz", True)
            idx = np.where(M > 0)
            lo = np.array([q.min() for q in idx])
            hi = np.array([q.max() + 1 for q in idx])
            T = np.eye(4)
            T[:3, 3] = lo
            target = rim(M[tuple(slice(l, h) for l, h in zip(lo, hi))], A @ T)
            if target is None:
                skip.touch()
                del M
                continue
            with np.load(cache / f"{i}.npz") as a:
                cnt = a["y"][1:3].sum()
            C = target["c"]
            side = width(cnt, A, M.shape)
            mask = cube(M, A, C, side, 0)
            del M
            V, B = load_scan(base / f"pat{i}_orig.nii.gz")
            x = local(V, B, C, side)
            del V
            # Supervise a soft disk matching the training proxy, plus its center.
            u = XYZ @ target["d"][0]
            v = XYZ @ target["d"][16]
            z = XYZ @ target["n"]
            angle = np.arctan2(v, u) * 32 / np.pi
            edge = np.interp(angle, np.arange(64), target["r"], period=64) * W / side
            disk = np.exp(
                -0.5
                * ((z / 1.25) ** 2 + (np.maximum(np.hypot(u, v) - edge, 0) / 0.95) ** 2)
            )
            center = np.exp(-0.5 * (XYZ**2).sum(-1) / 2.1**2)
            y = np.stack([mask == 1, mask == 2, disk, center]).astype("f")
            with (folder / "cache.tmp").open("wb") as f:
                np.savez(f, x=x, y=y)
            (folder / "cache.tmp").replace(p)
            print(i, round(side, 1), round(np.median(target["r"]), 2), flush=True)
        if not todo or not watch or (folder / "done").exists():
            break
        time.sleep(3)


if __name__ == "__main__":
    build(*[Path(p) for p in sys.argv[1:4]], "--watch" in sys.argv)
