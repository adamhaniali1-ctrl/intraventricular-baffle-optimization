"""Cubic higher-resolution sampling around a whole-scan localization."""

import numpy as np
from scipy.ndimage import map_coordinates
from scan import D

W = 48
XYZ = np.moveaxis(np.indices([W] * 3, dtype="f"), 0, -1) - (W - 1) / 2


def width(count, A, shape):
    vol = abs(np.linalg.det(A[:3, :3])) * np.prod((np.array(shape) - 1) / (D - 1))
    return float(np.clip(1.85 * np.cbrt(max(count, 1) * vol), 55, 155))


def cube(V, A, C, side, order=1):
    xyz = C + XYZ * side / W
    ijk = np.einsum("...j,ij->i...", xyz - A[:3, 3], np.linalg.inv(A[:3, :3]))
    return map_coordinates(V, ijk, order=order, mode="constant")


def local(V, A, C, side):
    y = cube(V, A, C, side)
    y = np.clip(y, 0, np.percentile(y, 99.8))
    if y.std() < 1.0e-6:
        return None
    return ((y - y.mean()) / y.std()).astype("f")
