"""Derive a small local surface only. Full source segmentations are not saved here."""

import numpy as np, sys, hashlib, csv
from pathlib import Path
from scipy.ndimage import (
    map_coordinates,
    gaussian_filter,
    minimum_filter,
    maximum_filter,
)


def chart(mask, step):
    box = np.where(mask)
    crop = mask[tuple(slice(max(0, x.min() - 1), x.max() + 2) for x in box)]
    candidates = []
    pitch = 0.75
    for axis in range(3):
        q = np.moveaxis(crop, axis, -1)
        dx = np.delete(step, axis)
        grid = (
            np.indices(np.ceil((np.array(q.shape[:2]) - 1) * dx / pitch).astype(int))
            * pitch
            / dx[:, None, None]
        )
        thick = map_coordinates(q.sum(2) * step[axis], grid, order=1)
        valid = minimum_filter(thick, 17, mode="constant") > 8 * pitch
        for sign in (1, -1):
            ray = q[:, :, ::sign]
            front = ray.argmax(2) * step[axis] / pitch
            low = map_coordinates(front, grid, order=1)
            grad = np.hypot(*np.gradient(gaussian_filter(low, 0.85)))
            score = np.where(valid, maximum_filter(grad, 15), np.inf)
            i, j = np.unravel_index(score.argmin(), score.shape)
            if np.isfinite(score[i, j]):
                z = map_coordinates(
                    front,
                    (
                        (
                            np.indices((113, 113)) / 8
                            + np.array([i - 7, j - 7])[:, None, None]
                        )
                        * pitch
                        / dx[:, None, None]
                    ),
                    order=1,
                )
                w = gaussian_filter(z, 5, mode="nearest")
                candidates.append((score[i, j], axis, sign, i, j, w - w.mean()))
    if not candidates:
        return None
    return min(candidates, key=lambda x: x[0])


if __name__ == "__main__":
    import nibabel as nib

    out = {}
    rows = []
    for k in [32, 33, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45]:
        f = Path(sys.argv[1]) / ("pat%d_orig_seg.nii.gz" % k)
        a = nib.load(f)
        v = chart(np.asanyarray(a.dataobj) == 2, np.array(a.header.get_zooms(), float))
        if v is None:
            print(k, "no chart")
            continue
        score, axis, sign, i, j, w = v
        print(k, round(score, 3), round(np.ptp(w), 2), flush=True)
        out["%03d" % k] = w
        rows.append(
            dict(
                study="%03d" % k,
                source=f.name,
                sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
                axis=axis,
                sign=sign,
                i=i,
                j=j,
                score=score,
                relief_units=np.ptp(w),
            )
        )
        if len(out) == 12:
            break
    assert len(out) == 12
    np.savez_compressed("walls_rep.npz", **out)
    with open("walls_rep.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
