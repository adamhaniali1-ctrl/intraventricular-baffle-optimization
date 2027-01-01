"""Local plane estimates in a supplied, approximately centered coordinate frame."""

import numpy as np, torch
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial.transform import Rotation
from votes import R, Z

theta = np.arange(64) * np.pi / 32
UV = np.c_[np.cos(theta), np.sin(theta)]


def radial_sections(V, A, rough):
    """Trilinear interpolation on 64 radial r,z sections. Omit incomplete spokes."""
    C, D, N = rough["c"], rough["d"], rough["n"]
    radius = float(np.median(rough["r"]))
    points = C + radius * (
        R[None, None, :, None] * D[:, None, None, :] + Z[None, :, None, None] * N
    )
    ijk = np.einsum("...i,ji->...j", points - A[:3, 3], np.linalg.inv(A[:3, :3]))
    valid = ((ijk >= 0) & (ijk <= np.array(V.shape) - 1)).all((1, 2, 3))
    if valid.sum() < 32:
        return None, valid
    im = map_coordinates(V, np.moveaxis(ijk, -1, 0), order=1, mode="nearest")
    low, high = np.percentile(im[valid], [3, 97])
    if high - low < 1e-7:
        return None, valid
    return np.clip((im - low) / (high - low), -0.25, 1.25).astype("f"), valid


@torch.no_grad()
def observe(section, model):
    if model is None:
        # Classical control selects strongest outward drop in smoothed intensity.
        contrast = -gaussian_filter(section, (0, 1.4, 1.15), order=(0, 0, 1))
        score = torch.from_numpy(contrast * 30)
    else:
        score = model(torch.from_numpy(section[:, None]))
    # Same exclusion of outermost bins for all methods. Take a local sub-bin centroid.
    p = score.numpy().copy()
    p[:, [0, -1], :] = -1e8
    p[:, :, [0, -1]] = -1e8
    k = p.reshape(len(p), -1).argmax(1)
    zi, ri = np.divmod(k, len(R))
    prior = np.exp(p - p.max((1, 2), keepdims=True))
    use = prior * (
        (abs(Z[None, :, None] - Z[zi, None, None]) <= 0.125)
        & (abs(R[None, None, :] - R[ri, None, None]) <= 0.125)
    )
    tot = use.sum((1, 2))
    rc = (use * R).sum((1, 2)) / tot
    zc = (use * Z[:, None]).sum((1, 2)) / tot
    w = tot / prior.sum((1, 2))
    return rc, zc, w


def ls(X, y, w):
    if (w > 0).sum() < X.shape[1]:
        return None
    a = w**0.5
    b, _, rank, s = np.linalg.lstsq(X * a[:, None], y * a, rcond=None)
    return b if rank == X.shape[1] and s[0] < 40 * s[-1] else None


def single(obs, valid, robust=False):
    r, z, w = obs
    X = np.column_stack([np.ones(64), r[:, None] * UV])
    beta = ls(X, z, w * valid)
    if robust:
        for i in range(6):
            if beta is None:
                return None
            beta = ls(X, z, w * valid / (1 + ((z - X @ beta) / 0.12) ** 2))
    return beta


def pairdata(obs, valid):
    r, z, w = obs
    rp, rm = np.split(r, 2)
    zp, zm = np.split(z, 2)
    # Opposing votes cancel unknown tilt even when opposite radii are unequal.
    depth = (rm * zp + rp * zm) / (rp + rm)
    slope = (zp - zm) / (rp + rm)
    weights = np.sqrt(w[:32] * w[32:]) * (valid[:32] & valid[32:])
    return depth, slope, weights


def paired(data):
    d, t, w = data
    if (w > 0).sum() < 5:
        return None
    ix = d.argsort()
    center = d[ix[np.searchsorted(np.cumsum(w[ix]), 0.5 * w.sum())]]
    weights = w / (1 + ((d - center) / 0.11) ** 2)
    g = ls(UV[:32], t, weights)
    for _ in range(6):
        if g is None:
            return None
        residual = ((d - center) / 0.11) ** 2 + ((t - UV[:32] @ g) / 0.14) ** 2
        weights = w / (1 + residual)
        center = np.average(d, weights=weights)
        g = ls(UV[:32], t, weights)
    return None if g is None else np.r_[center, g]


def size(b):
    return np.sqrt(b[0] ** 2 + np.sum(b[1:] ** 2) / 2)


def guard(data, b):
    d, t, w = data
    if b is None or np.sum(w > 0.18) < 12:
        return "review"
    if np.hypot(*b[1:]) > np.tan(np.deg2rad(34)) or abs(b[0]) > 0.44:
        return "review"
    if (
        np.average(
            (abs(d - b[0]) < 0.12) & (abs(t - UV[:32] @ b[1:]) < 0.16), weights=w
        )
        < 0.55
    ):
        return "review"
    h = (np.arange(32) // 4) % 2
    halves = [paired((d, t, w * (h == j))) for j in range(2)]
    if any(v is None for v in halves) or size(halves[0] - halves[1]) > 0.125:
        return "review"
    if size(b) < 0.08:
        return "hold"
    return "apply"


def transform(rough, b):
    """Minimal rotation and normal translation. No independent lateral recentering."""
    normal = rough["n"]
    axes = rough["d"][[0, 16]]
    dest = normal - np.einsum("i,ij->j", b[1:], axes)
    dest /= np.linalg.norm(dest)
    axis = np.cross(normal, dest)
    length = np.linalg.norm(axis)
    turn = Rotation.from_rotvec(
        axis * (np.arctan2(length, normal @ dest) / max(length, 1.0e-12))
    )
    C = rough["c"] + b[0] * np.median(rough["r"]) * normal
    D = turn.apply(rough["d"])
    return dict(c=C, n=dest, d=D, r=rough["r"].copy(), loop=C + D * rough["r"][:, None])


def methods(obs, valid):
    data = pairdata(obs, valid)
    b = paired(data)
    action = guard(data, b)
    return {
        "least_squares": single(obs, valid),
        "robust": single(obs, valid, True),
        "opposite": b,
        "guarded": b if action == "apply" else np.zeros(3),
    }, action
