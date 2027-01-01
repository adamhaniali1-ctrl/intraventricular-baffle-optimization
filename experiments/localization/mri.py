"""Reference and sampling geometry."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull, cKDTree


def rim(mask, A, boundary=False):
    # LV/RV contact squares in half-voxel units. Require a shared edge to link two squares.
    faces = []
    for i in range(3):
        a = np.moveaxis(mask, i, 0)
        f = ((a[:-1] == 1) & (a[1:] == 2)) | ((a[:-1] == 2) & (a[1:] == 1))
        mids = 2 * np.argwhere(np.moveaxis(f, 0, i))
        mids[:, i] += 1
        offsets = np.zeros((4, 3), int)
        offsets[:, (i + 1) % 3] = [-1, 1, 1, -1]
        offsets[:, (i + 2) % 3] = [-1, -1, 1, 1]
        faces.extend(mids[:, None] + offsets)
    if len(faces) < 3:
        return None
    links = []
    seen = {}
    for j, square in enumerate(faces):
        for x, y in zip(square, np.roll(square, 1, axis=0)):
            key = tuple(sorted([tuple(x), tuple(y)]))
            links.append((j, seen.setdefault(key, j)))
    graph = coo_matrix(
        (np.ones(len(links)), np.array(links).T), shape=(len(faces),) * 2
    )
    n, c = connected_components(graph, directed=False)
    size = np.bincount(c)
    if size.max() < 3:
        return None
    if boundary:
        from collections import Counter

        edges = Counter(
            tuple(sorted((tuple(x), tuple(y))))
            for square in np.array(faces)[c == size.argmax()]
            for x, y in zip(square, np.roll(square, 1, axis=0))
        )
        verts = sorted({v for edge, count in edges.items() if count == 1 for v in edge})
        return np.asarray(verts).reshape(-1, 3) @ A[:3, :3].T / 2 + A[:3, 3]
    v = np.unique(np.array(faces)[c == size.argmax()].reshape(-1, 3), axis=0) / 2
    world = np.einsum("ij,kj->ik", v, A[:3, :3]) + A[:3, 3]
    center = world.mean(0)
    _, s, axes = np.linalg.svd(world - center, full_matrices=False)
    if s[1] < 1.0e-6:
        return None
    hull = ConvexHull(np.einsum("ij,kj->ik", world - center, axes[:2]))
    theta = np.arange(64) * np.pi / 32
    uv = np.stack([np.cos(theta), np.sin(theta)], 1)
    cos = np.einsum("ij,kj->ik", uv, hull.equations[:, :2])
    radii = np.min(
        np.divide(
            -hull.equations[:, 2],
            cos,
            out=np.full_like(cos, np.inf),
            where=cos > 1.0e-10,
        ),
        1,
    )
    assert np.isfinite(radii).all() and radii.min() > 0
    dirs = np.einsum("ij,jk->ik", uv, axes[:2])
    return dict(
        c=center,
        d=dirs,
        n=axes[2],
        r=radii,
        loop=center + dirs * radii[:, None],
        area=hull.volume,
        faces=size.max(),
        parts=n,
        ratio=size.max() / sum(size),
        rms=s[2] / np.sqrt(len(v)),
    )


def dense(x):
    a = np.arange(12) / 12
    return (
        x[:, None, :] + (np.roll(x, -1, axis=0) - x)[:, None, :] * a[None, :, None]
    ).reshape(-1, 3)


def dist(x, y):
    u, v = dense(x), dense(y)
    p, q = cKDTree(u).query(v)[0], cKDTree(v).query(u)[0]
    return (p.mean() + q.mean()) / 2, max(np.percentile(p, 95), np.percentile(q, 95))


def chart(rough, A):
    # Construct only from the supplied prediction. No label-based recentering.
    dr = max(np.median(rough["r"]) / 22, rough["r"].max() / 40)
    dz = np.mean(np.linalg.norm(A[:3, :3], axis=0))
    r = rough["r"] / dr
    grid = (
        rough["c"]
        + np.arange(48)[None, None, :, None] * dr * rough["d"][None, :, None, :]
        + np.arange(-2, 3)[:, None, None, None] * dz * rough["n"]
    )
    return dr, dz, r, grid
