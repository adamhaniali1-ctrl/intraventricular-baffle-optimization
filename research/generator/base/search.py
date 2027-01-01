import json, numpy as np
from pathlib import Path
from scipy.ndimage import map_coordinates


def field(key):
    if isinstance(key, np.ndarray):
        w = key.copy()
        return lambda x, y: map_coordinates(
            w, np.array([x, y]) * 8, order=1, mode="nearest"
        )
    if key == "bowl":
        return lambda x, y: 0.044 * (x - 7) ** 2 + 0.052 * (y - 7) ** 2
    if key == "saddle":
        return lambda x, y: 0.055 * (x - 7) ** 2 - 0.05 * (y - 7) ** 2
    if key == "wave":
        return lambda x, y: 1.25 * np.sin(x * 0.56 + y * 0.19) + 0.025 * (y - 7) ** 2
    if key == "plane":
        return lambda x, y: 0 * x
    w = np.load("tiles/" + key + ".npz")["w"]
    return lambda x, y: map_coordinates(
        w, np.array([x, y]) * 8, order=1, mode="nearest"
    )


keys = ["plane", "bowl", "saddle", "wave", "000", "025", "034", "035"]
