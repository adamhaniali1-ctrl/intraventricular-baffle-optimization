"""Research prototype for an aligned five-plane chart only."""

from pathlib import Path
import argparse, numpy as np, torch
from torch.nn import functional as F
from model import Rim
from ring import decode, marginals
from phantom import encode, group


def sample_volume(volume, affine, xyz):
    """Trilinear sampling. xyz is [5,angles,bins,3] in physical space.
    volume[i,j,k] uses affine @ [i,j,k,1] to map to those coordinates.
    """
    vol = torch.as_tensor(volume, dtype=torch.float32)
    mat = torch.as_tensor(affine, dtype=torch.float64)
    pos = torch.as_tensor(xyz, dtype=torch.float64)
    if (
        vol.ndim != 3
        or min(vol.shape) < 2
        or mat.shape != (4, 4)
        or pos.shape != (5, 64, 48, 3)
    ):
        raise ValueError("Expected 3D volume, 4x4 affine and [5,64,48,3] grid")
    ijk = (pos - mat[:3, 3]) @ torch.linalg.inv(mat[:3, :3]).T
    grid = 2 * ijk / (torch.tensor(vol.shape) - 1) - 1
    if not torch.isfinite(grid).all() or grid.abs().max() > 1.000001:
        raise ValueError("Grid extends outside image")
    grid = grid.flip(-1).float()[None]
    return F.grid_sample(vol[None, None], grid, mode="bilinear", align_corners=True)[
        0, 0
    ].numpy()


def infer(rough, width, profiles, grid=None, method="stack"):
    """Predict the central rim. Requires a complete pre-aligned sampling chart."""
    if method not in ("center", "paired", "share", "straight", "broken", "stack"):
        raise ValueError("Unknown method")
    ck = torch.load(
        Path(__file__).with_name("runs") / f"{method}_ready.pt",
        weights_only=True,
        map_location="cpu",
    )
    net = Rim(method)
    net.load_state_dict(ck["state"])
    net.eval()
    if np.shape(profiles) != (5, 64, 48):
        raise ValueError("Expected [5,64,48] profiles")
    if np.min(np.std(profiles, axis=(1, 2))) < 1e-5:
        raise ValueError("Missing or flat image plane")
    x = encode(
        *(
            torch.as_tensor(v, dtype=torch.float32)[None]
            for v in (rough, width, profiles)
        )
    )
    with torch.no_grad():
        u, _ = net(x)
    idx = decode(u, ck["smooth"])[0].numpy()
    p = marginals(u, ck["smooth"])[0].numpy()
    out = dict(index=idx, probability=p, border_mass=p[:, [0, -1]].sum(1))
    if grid is not None:
        if np.shape(grid) != (5, 64, 48, 3) or not np.isfinite(grid).all():
            raise ValueError("Incorrect 3D chart")
        out["xyz"] = grid[2, np.arange(64), idx]
    return out


if __name__ == "__main__":
    torch.set_num_threads(1)
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("destination")
    ap.add_argument("--method", default="stack")
    args = ap.parse_args()
    if args.source == "demo":
        y, o, w, img = group(1, 99087, "real_edge")
        result = infer(o[0], w[0], img[0], method=args.method)
        print(
            "Single synthetic example MAE in bins:", abs(result["index"] - y[0]).mean()
        )
    else:
        with np.load(args.source, allow_pickle=False) as f:
            grid = f.get("xyz")
            img = (
                f["profiles"]
                if "profiles" in f
                else sample_volume(f["volume"], f["affine"], grid)
            )
            result = infer(f["radius"], f["width"], img, grid, args.method)
    with open(args.destination, "xb") as f:
        np.savez_compressed(f, **result)
