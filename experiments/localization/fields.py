"""Generate image-only fields. Masks are read separately for offline evaluation."""

from pathlib import Path
import numpy as np, torch, sys
from scipy.ndimage import map_coordinates
from automatic import ensemble, peak, load_locator
from focus import width
from locator import Locator
from scan import load_scan, coarse, D
from fetch_orig import TRAIN, TEST
from folds import split

W = 80


def xyz(A, v):
    return np.einsum("ij,...j->...i", A[:3, :3], v) + A[:3, 3]


def fields(V, A, model):
    maps = ensemble(coarse(V), model, 1).mean(0)
    step = (np.asarray(V.shape) - 1) / (D - 1)
    T = A @ np.diag([*step, 1.0])
    idx = peak(maps[3])
    C = xyz(T, idx)
    count = sum(int((g > 0.45).sum()) for g in maps[1:3])
    side = width(count, A, V.shape)
    # Center a larger context volume between ventricular support and the coarse peak.
    h = maps[1:3].sum(0) ** 2
    g = np.moveaxis(np.indices(h.shape), 0, -1)
    avg = (h[..., None] * g).sum((0, 1, 2)) / max(h.sum(), 1e-8)
    ctr = C + 0.45 * (xyz(T, avg) - C)
    grid = np.moveaxis(np.indices([W] * 3, dtype="f"), 0, -1)
    space = side * 1.45 / W
    origin = ctr - space * (W - 1) / 2
    image = map_coordinates(
        V,
        np.moveaxis(xyz(np.linalg.inv(A), origin + space * grid), -1, 0),
        order=1,
        mode="constant",
    )
    lo, hi = np.percentile(image, [3, 98])
    image = np.clip((image - lo) / max(hi - lo, 1e-6), 0, 1.5).astype("f")
    return dict(
        maps=maps,
        T=T,
        C=C,
        side=side,
        count=count,
        image=image,
        origin=origin,
        space=space,
    )


def build(base, dest, weights):
    dest.mkdir(exist_ok=True)
    for j, exclude in enumerate(split()):
        if len(sys.argv) > 4 and str(j) not in sys.argv[4:]:
            continue
        meta = torch.load(
            weights / f"coarse_{j}.pt", map_location="cpu", weights_only=True
        )
        assert set(meta["ids"]) == set(TRAIN) - set(exclude)
        model = Locator()
        model.load_state_dict(meta["weights"])
        model.eval().to(memory_format=torch.channels_last_3d)
        for i in exclude:
            path = dest / f"{i}.npz"
            if path.exists():
                continue
            V, A = load_scan(base / f"pat{i}_orig.nii.gz")
            r = fields(V, A, model)
            del V
            np.savez(path, **r)
            print(i, j, flush=True)


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:4]))
