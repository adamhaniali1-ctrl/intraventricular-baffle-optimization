import numpy as np
from plane import size


def constrained(b, other, rough, A, valid, agreement):
    if b is None or valid.sum() < 48 or (agreement and other is None):
        return np.zeros(3), "review"
    radius = np.median(rough["r"])
    uncertainty = 2 * np.mean(np.linalg.norm(A[:3, :3], axis=0)) / radius
    if agreement:
        uncertainty = max(uncertainty, size(b - other))
    if abs(b[0]) > 0.60 or np.linalg.norm(b[1:]) > 0.84:
        return np.zeros(3), "review"
    length = size(b)
    if length <= uncertainty:
        return np.zeros(3), "hold"
    return b * (1 - (uncertainty / length) ** 2), "apply"
