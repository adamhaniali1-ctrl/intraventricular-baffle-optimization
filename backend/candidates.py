"""Display-only embedding of archived DPBS shapes. No surgical constraints."""

import struct
from pathlib import Path
import numpy as np
from scipy import ndimage
from scipy.interpolate import PchipInterpolator

with np.load(Path(__file__).with_name("profiles.npz")) as data:
    IDS = data["ids"]
    PROFILES = data["shapes"]
T = np.linspace(0, 1, 61)
U = np.linspace(-1, 1, 31)
COLORS = [
    [255, 181, 56],
    [255, 242, 195],
    [114, 238, 231],
    [249, 152, 198],
    [74, 202, 235],
]
means = PROFILES.mean(2)
PICKS = [
    0,
    int(means[:, 0].argmin()),
    int(means[:, 0].argmax()),
    int(means[:, 1].argmin()),
    int(means[:, 1].argmax()),
    int(np.ptp(PROFILES[:, 0], axis=1).argmax()),
]


def unit(v):
    return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def interface(mask, other, spacing):
    # Midpoints where the RV label shares a voxel face with LV or aorta.
    roi = (mask == 2) & ndimage.binary_dilation(mask == other)
    cc, _ = ndimage.label(roi, np.ones((3, 3, 3)))
    largest = np.argmax(np.bincount(cc.ravel())[1:]) + 1
    coords = np.argwhere(cc == largest)
    centers = []
    for d in np.vstack([np.eye(3, dtype=int), -np.eye(3, dtype=int)]):
        n = coords + d
        valid = (n >= 0).all(1) & (n < mask.shape).all(1)
        centers.extend(coords[valid][mask[tuple(n[valid].T)] == other] + d * 0.5)
    return np.mean(centers, axis=0) * spacing


def frame(meta, mask):
    spacing = np.array(meta["spacing"])
    start, end = [interface(mask, i, spacing) for i in [1, 5]]
    axis = unit(end - start)
    length = np.linalg.norm(end - start)
    mid = (start + end) * 0.5
    rv = np.argwhere(mask == 2) * spacing
    dv = rv - mid
    near = rv[
        (np.abs(np.einsum("ij,j->i", dv, axis)) < 0.14 * length)
        & (np.linalg.norm(dv, axis=1) < 0.5 * length)
    ]
    outward = near.mean(0) - mid
    outward = unit(outward - axis * (outward @ axis))
    across = unit(np.cross(outward, axis))
    return start, end, outward, across, length


def loft(f, idx):
    start, end, outward, across, length = f
    scale = length / 40
    center, w, h = (
        PchipInterpolator(np.linspace(0, 1, 21), PROFILES[idx], axis=1)(T) * scale
    )
    bell = np.sin(np.pi * T)
    spine = start + (end - start) * T[:, None]
    spine += bell[:, None] * ((0.15 * length) * outward + center[:, None] * across)
    tangent = unit(np.gradient(spine, axis=0))
    lat = unit(np.cross(outward, tangent))
    high = unit(np.cross(tangent, lat))
    skin = (
        spine[:, None, :]
        + (w[:, None] * U)[..., None] * lat[:, None, :]
        + (h[:, None] * (0.55 - U**2))[..., None] * high[:, None, :]
    )
    return spine, skin, w, h


def grid(m, n):
    a = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).ravel()
    return (a[:, None] + [0, n, n + 1, 0, n + 1, 1]).reshape(-1, 3)


def mesh(points, tris):
    p = points.reshape(-1, 3)
    a, b, c = p[tris].transpose(1, 0, 2)
    fn = np.cross(b - a, c - a)
    normals = np.zeros_like(p)
    for col in tris.T:
        np.add.at(normals, col, fn)
    return np.hstack([p, unit(normals)]).astype("<f4"), tris.astype("<u4")


def tube(points, r):
    tangent = unit(np.gradient(points, axis=0))
    frame = np.eye(3)[np.argmin(np.abs(tangent[0]))]
    basis = []
    for t in tangent:
        frame = unit(frame - t * (frame @ t))
        basis.append(frame)
    x = np.array(basis)
    y = np.cross(tangent, x)
    ring = np.linspace(0, 2 * np.pi, 11)
    return points[:, None, :] + r * (
        np.cos(ring)[:, None] * x[:, None, :] + np.sin(ring)[:, None] * y[:, None, :]
    )


def parts(f, idx):
    spine, skin, w, h = loft(f, idx)
    yield from surface_parts(f, spine, skin)


def surface_parts(f, spine, skin):
    edge = f[4] * 0.009
    yield mesh(skin, grid(len(T), len(U)))
    seams = [tube(skin[:, i], edge) for i in [0, -1]]
    yield mesh(
        np.concatenate(seams),
        np.vstack([grid(len(T), 11), grid(len(T), 11) + len(T) * 11]),
    )
    for k in [0, -1]:
        yield mesh(
            tube(np.vstack([skin[k], skin[k, 0]]), edge * 1.5), grid(len(U) + 1, 11)
        )
    yield mesh(tube(spine, edge * 1.2), grid(len(T), 11))


def encode(pieces):
    return b"".join(
        struct.pack("<II", len(verts), tris.size) + verts.tobytes() + tris.tobytes()
        for verts, tris in pieces
    )


def catalog(f):
    items = []
    for i, k in enumerate(IDS):
        spine, skin, w, h = loft(f, i)
        a, b, c = skin.reshape(-1, 3)[grid(len(T), len(U))].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, c - a), axis=1).sum() * 0.5
        items.append(
            dict(
                id=int(k),
                width=round(float(2 * w.max()), 1),
                height=round(float(h.max()), 1),
                area=round(float(area), 1),
                profile=PROFILES[i].round(2).tolist(),
            )
        )
    return dict(
        items=items,
        picks=PICKS,
        colors=COLORS,
        start=f[0].tolist(),
        end=f[1].tolist(),
        normal=f[2].tolist(),
        length=float(f[4]),
    )
