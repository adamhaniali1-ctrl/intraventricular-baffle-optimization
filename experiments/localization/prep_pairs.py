"""Training only. Sample wide contexts so translations include new physical tissue."""

from pathlib import Path
import sys, numpy as np
from scipy.ndimage import map_coordinates
from scan import load_scan
from fetch_orig import TRAIN
from focus import W

G = np.moveaxis(np.indices([80] * 3, dtype="f"), 0, -1) - 39.5


def prepare(base, fields, targets, dest):
    dest.mkdir(exist_ok=True)
    for i in TRAIN:
        path = dest / f"{i}.npz"
        if path.exists():
            continue
        with np.load(fields / path.name) as q, np.load(targets / path.name) as t:
            side = float(q["side"])
            C = t["c"] if t.files else q["C"]

            def sample(s, order):
                V, A = load_scan(base / f"pat{i}_orig{s}.nii.gz", order == 0)
                ijk = np.einsum(
                    "...j,ij->i...",
                    G * side / W + C - A[:3, 3],
                    np.linalg.inv(A[:3, :3]),
                )
                return map_coordinates(V, ijk, order=order, mode="constant")

            x = sample("", 1)
            m = sample("_seg", 0)
            disk = np.zeros_like(x)
            center = np.zeros_like(x)
            if t.files:
                u, v, z = [G @ a for a in [t["d"][0], t["d"][16], t["n"]]]
                edge = (
                    np.interp(
                        np.arctan2(v, u) * 32 / np.pi, np.arange(64), t["r"], period=64
                    )
                    * W
                    / side
                )
                disk = np.exp(
                    -0.5
                    * (
                        (z / 1.25) ** 2
                        + (np.maximum(np.hypot(u, v) - edge, 0) / 0.95) ** 2
                    )
                )
                center = np.exp(-0.5 * (G**2).sum(-1) / 2.1**2)
            np.savez(
                path,
                x=x.astype("f"),
                y=np.stack([m == 1, m == 2, disk, center]).astype("f"),
                positive=bool(t.files),
            )
            print(i, side, bool(t.files), flush=True)


if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
