"""Standalone loading, RAS alignment and modest-resolution whole-scan sampling."""

import numpy as np
import nibabel as nib
from scipy.ndimage import map_coordinates, gaussian_filter

D = np.array([32, 48, 48])


def load_scan(path, mask=False):
    from pathlib import Path

    if Path(path).is_dir():
        if mask:
            raise ValueError("Reference uses NIfTI")
        from series import read_series

        n = read_series(path)
    else:
        n = nib.load(path)
    if n.ndim != 3 or min(n.shape) < 16 or n.header.get_xyzt_units()[0] != "mm":
        raise ValueError("Expected one reconstructed 3D volume in millimeters.")
    a = np.array(n.affine)
    if not np.isfinite(a).all() or abs(np.linalg.det(a[:3, :3])) < 1e-7:
        raise ValueError("Invalid affine")
    b = a[:3, :3] / np.linalg.norm(a[:3, :3], axis=0)
    if not np.allclose(b.T @ b, np.eye(3), atol=1e-4):
        raise ValueError("Sheared axes unsupported")
    orient = nib.orientations.io_orientation(a)
    V = np.asarray(n.dataobj, dtype=np.uint8 if mask else np.float32)
    if not np.isfinite(V).all():
        raise ValueError("Nonfinite volume")
    return nib.orientations.apply_orientation(
        V, orient
    ), a @ nib.orientations.inv_ornt_aff(orient, n.shape)


def grid(v):
    return (
        np.indices(D, dtype="f")
        * ((np.array(v.shape) - 1) / (D - 1))[:, None, None, None]
    )


def coarse(v):
    # Smooth a regular subsample before interpolation to avoid a full-resolution blur.
    step = np.maximum(1, (np.array(v.shape) / D / 3).astype(int))
    u = v[tuple(slice(None, None, k) for k in step)]
    y = map_coordinates(
        gaussian_filter(u, 0.38 * np.array(u.shape) / D),
        grid(v) / step[:, None, None, None],
        order=1,
        mode="nearest",
    )
    hi = np.percentile(y, 99.8)
    y = np.clip(y, 0, hi)
    if y.std() < 1e-6:
        raise ValueError("Uniform MRI")
    return ((y - y.mean()) / y.std()).astype("f")
