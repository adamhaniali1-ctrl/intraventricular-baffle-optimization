"""Exploratory geometry only. Do not substitute this for the default planar outline."""

import numpy as np
from plane import radial_sections, observe
from engine import net


def residual(xy, z, weight):
    # Separate global offset and tilt from cyclic local height.
    n = len(z)
    basis = np.column_stack((np.ones(n), xy))
    if np.linalg.matrix_rank(basis[weight > 0]) < 3:
        raise ValueError("Insufficient angular support")
    null = np.linalg.qr(basis, mode="complete")[0][:, 3:]
    d = np.roll(np.eye(n), 1, 0) + np.roll(np.eye(n), -1, 0) - 2 * np.eye(n)
    X = np.column_stack((basis, null))
    reg = np.zeros((n, n))
    dn = np.einsum("ij,jk->ik", d, null)
    reg[3:, 3:] = 8 * np.einsum("ji,jk->ik", dn, dn)
    fit = np.linalg.solve(
        np.einsum("ij,jk->ik", X.T * weight, X) + reg,
        np.einsum("ij,j->i", X.T * weight, z),
    )
    return np.einsum("ij,j->i", null, fit[3:])


def experimental(V, A, chart, loop):
    im, ok = radial_sections(V, A, chart)
    if im is None or not ok.all():
        return None
    rc, zc, w = observe(im, net("vote", 12))
    s = np.median(chart["r"])
    xy = (loop - chart["c"]) @ chart["d"][[0, 16]].T
    w *= np.exp(-0.5 * ((np.linalg.norm(xy, axis=1) / s - rc) / 0.15) ** 2)
    if (w > 0.01).sum() < 32:
        return None
    h = residual(xy, zc * s, w)
    if np.max(abs(h)) > 0.5 * s:
        return None
    q = loop + h[:, None] * chart["n"]
    ijk = (q - A[:3, 3]) @ np.linalg.inv(A[:3, :3]).T
    if not ((ijk >= 0) & (ijk <= np.array(V.shape) - 1)).all():
        return None
    return q
