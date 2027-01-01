import json, numpy as np, ctypes as c, time, os
from pathlib import Path
from scipy.ndimage import label
from search import field, keys
from surface import wall, lift, sample, certify, covers

directions = np.array(
    [
        [1, 0, 0],
        [0, 1, 0],
        [0, 0, 1],
        [1, 1, 0],
        [1, -1, 0],
        [1, 0, 1],
        [1, 0, -1],
        [0, 1, 1],
        [0, 1, -1],
    ]
)


def patch(key, j):
    d = json.load(open(f"proposals/{key}{j-1}.json"))["history"][-1]
    v, t = wall(field(key))
    f, r, z = lift(v, t, d["strips"])
    certify(v, f, r, z)
    return v, t, z, d


def domain(key, j, D, side, shift=0, phase=0.5):
    v, t, z, d = patch(key, j)
    x, y = (np.indices((14 * D,) * 2) + 0.5) / D
    b = sample(v[:, 2], x, y)
    top = b + sample(z, x, y)
    low, high = (b, top) if side == "A" else (top, b + 6)
    a = (
        np.arange(np.floor(low.min() * D) - 1, np.ceil(high.max() * D) + 1) + phase
    ) / D
    mask = (a >= low[:, :, None]) & (a < high[:, :, None])
    lab, _ = label(mask)
    count = np.bincount(lab.ravel())[1:]
    mask = lab == (count.argmax() + 1)
    i, k, l = np.nonzero(mask)
    X = x[i, k]
    Y = y[i, k]
    Z = a[l]
    if side == "A":
        base = mask.argmax(axis=-1)[i, k] == l

        def port(x0, y0):
            p = base & (abs(X - x0) < 1.5) & (abs(Y - y0) < 1.5)
            assert p.sum() == (3 * D) ** 2
            return p

        inlet = port(3, 7 + shift)
        outlet = port(11, 7)
        axial = X
        section = (X >= 5) & (X < 9)
    else:
        inlet = k == 0
        outlet = k == 14 * D - 1
        axial = Y
        section = (Y >= 3) & (Y < 11)
    return (
        mask,
        inlet,
        outlet,
        axial,
        section,
        np.c_[X, Y, Z],
        1 - count.max() / count.sum(),
    )
