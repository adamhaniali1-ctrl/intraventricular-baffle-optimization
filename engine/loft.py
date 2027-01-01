"""Inlet-locked, two-port research geometries in Slicer RAS coordinates."""

import numpy as np
from BaffleSearch import unit, contactPoints
from RimReview import frame
from Boundary import check_edges

N, M = 49, 64
FAMILIES = ["Direct", "Lateral", "Medial", "Early bend", "Late bend", "S-curve"]


def transport(a, b, x):
    k = np.cross(a, b)
    return (
        x
        + np.cross(k, x)
        + np.cross(k, np.cross(k, x)) / (1 + np.sum(a * b, axis=-1, keepdims=True))
    )


def tessellate():
    grid = np.arange(N * M).reshape(N, M)
    a, b = grid[:-1], grid[1:]
    c, d = np.roll(b, -1, axis=1), np.roll(a, -1, axis=1)
    tri = np.stack((a, d, c, a, c, b), axis=-1).reshape(-1, 3)
    expected = set()
    caps = []
    for k, row in enumerate(grid[[0, -1]]):
        for i, j in zip(row, np.roll(row, -1)):
            expected.add(tuple(sorted((i, j))))
            caps.append((N * M + k, j, i) if k == 0 else (N * M + k, i, j))
    check_edges(tri, expected)
    closed = np.vstack([tri, caps])
    if N * M + 2 - check_edges(closed, set()) + len(closed) != 2:
        raise ValueError("Topology")
    return tri, closed


def build(info, labels, rim, uncertainty=None):
    origin = np.asarray(info["origin"])
    step = np.array(info["spacing"])
    # The original model uses equally spaced radial rays. Recover the
    # common center from two diameters, even for a very asymmetric draw.
    A = np.stack([rim[32] - rim[0], rim[16] - rim[48]], 1)
    a = rim[0] + A[:, 0] * np.linalg.lstsq(A, rim[16] - rim[0], rcond=None)[0][0]
    if np.linalg.norm(np.cross(rim[:32] - a, rim[32:] - a), axis=1).max() > 1e-3:
        raise ValueError("Not radial")
    b = np.array(info["end"])
    D = np.linalg.norm(b - a)
    axis = (b - a) / D
    _, u, v, n = frame(rim, axis)
    contact = contactPoints(labels, origin, step, b)
    _, _, _, out = frame(contact, axis)
    # Retain a margin between the two end planes. The outlet is an estimated
    # contact ellipse, never proposed as a traced aortic annulus.
    for blend in np.linspace(0, 1, 41):
        normal = unit(out * (1 - blend) + axis * blend)
        if np.min((b - rim) @ normal) > 0.24 * D:
            break
    if np.dot(n, normal) < -0.4:
        normal = unit(normal + axis)
    rv = np.argwhere(labels == 2) * step + origin
    local = rv[np.linalg.norm(rv - (a + b) / 2, axis=1) < 0.65 * D]
    inward = local.mean(0) - (a + b) / 2
    across = (
        unit(np.cross(inward, n)) if np.linalg.norm(np.cross(inward, n)) > 1e-5 else u
    )
    if np.cross(rim[0] - a, rim[1] - a) @ n < 0:
        rim = rim[::-1]
    rim = np.roll(
        rim, -np.argmax((rim - a) @ across / np.linalg.norm(rim - a, axis=1)), axis=0
    )
    r0 = np.linalg.norm(rim - a, axis=1)
    rays = (rim - a) / r0[:, None]
    # Fit a projected ellipse to the spread of the RV-aorta contact points.
    for _ in range(32):
        trans = transport(n, normal, rays)
        U = np.array([trans[0], np.cross(normal, trans[0])]).T
        cov = np.cov(((contact - b) @ U).T) * 4
        r1 = 1 / np.sqrt(
            np.einsum("ij,jk,ik->i", trans @ U, np.linalg.inv(cov), trans @ U)
        )
        end = b + trans * r1[:, None]
        if ((end - a) @ n).min() > 0.16 * D:
            break
        normal = unit(0.8 * normal + 0.2 * n)
    t = np.linspace(0, 1, N)[:, None]
    normals = (1 - t) * n + t * normal
    # Intersection of signed-distance plane pencils with the a-to-b axis.
    fraction = t * (normal @ axis) / (normals @ axis)[:, None]
    originLine = a + fraction * (b - a)
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    dirs = transport(n, normals[:, None], rays)
    side = dirs[:, 0]
    up = np.cross(normals, side)

    def inside(p):
        ijk = np.floor((p - origin) / step + 0.5).astype(np.int32)
        return np.all((ijk >= 0) & (ijk < labels.shape), axis=-1) & (
            labels[tuple(np.moveaxis(ijk.clip(0, np.array(labels.shape) - 1), -1, 0))]
            == 2
        )

    # Steer a shared spine toward label support using a smooth, bounded shift.
    sample = np.linspace(-0.47, 0.47, 21) * D
    grid = (
        originLine[:, None, None]
        + side[:, None, None] * sample[:, None]
        + up[:, None, None] * sample[:, None, None]
    )
    weight = inside(grid) * np.exp(
        -((sample[:, None] ** 2 + sample**2) / (0.26 * D) ** 2)
    )
    wsum = weight.sum((1, 2))[:, None]
    delta = ((grid - originLine[:, None, None]) * weight[..., None]).sum(
        (1, 2)
    ) / np.maximum(wsum, 0.001)
    for _ in range(8):
        delta[1:-1] = 0.25 * (delta[2:] + 2 * delta[1:-1] + delta[:-2])
    delta -= normals * (delta * normals).sum(1, keepdims=True)
    arc = np.sin(t * np.pi)
    baseline = originLine + arc * delta * 0.82
    p = np.stack(
        np.meshgrid(
            np.arange(6),
            [-0.23, -0.06, 0.13, 0.29],
            [-0.21, -0.04, 0.15, 0.32],
            [-0.18, 0, 0.18],
            indexing="ij",
        ),
        -1,
    ).reshape(-1, 4)
    family = p[:, 0].astype(int)
    bow = np.array(
        [
            0 * arc,
            -arc,
            arc,
            -arc * (1 - t) * 1.65,
            arc * t * 1.65,
            np.sin(2 * t * np.pi),
        ]
    )
    lift = np.array(
        [0 * arc, arc * 0.24, arc * 0.24, arc * (1 - t), arc * t, arc * 0.53]
    )
    displace = (bow[family] * side + lift[family] * up) * (0.126 * D)
    # Regularize early bends and flares in proportion to the actual
    # directional shape spread and displacement under localization stress.
    if uncertainty is not None:
        width, refDirs, shift = uncertainty
        order = np.argmax(rays @ refDirs.T, axis=1)
        risk = width[order] / 2
        for _ in range(3):
            risk = (2 * risk + np.roll(risk, 1) + np.roll(risk, -1)) / 4
        bend_weight = D / (D + shift)
        displace *= 1 - (1 - bend_weight) * (1 - t)
    angle = (dirs * side[:, None]).sum(-1) ** 2
    base = (1 - t) * r0 + t * r1
    radial = base * (
        1
        + arc
        * (
            p[:, 1, None, None] * angle
            + p[:, 2, None, None] * (1 - angle)
            + p[:, 3, None, None] * np.cos(np.pi * t)
        )
    )
    if uncertainty is not None:
        damping = (1 - t) * (risk / (risk + r0))
        radial = base + (radial - base) * (1 - damping)
    # Pull the lower half of each section toward the first RV exit where
    # there is label evidence. The other half is the proposed sheet.
    center = baseline + displace
    probe = np.linspace(0.05, 1.8, 28)
    support = np.maximum(0, -(dirs * up[:, None]).sum(-1)) ** 0.7
    # Only six distinct spines require ray probes.
    valid = inside(
        center[::48, :, None, None]
        + dirs[:, :, None] * (base[..., None] * probe)[..., None]
    )
    first = np.argmin(valid, axis=-1)
    observed = valid[..., 0] & ~valid.all(-1) & (first > 5)
    exitR = base * np.maximum(0.25, probe[first] - 0.03)
    for q in np.array_split(np.arange(len(p)), 24):
        target = np.where(observed[family[q]], exitR[family[q]], radial[q])
        for _ in range(4):
            target[:, 1:-1] = 0.25 * (
                target[:, 2:] + 2 * target[:, 1:-1] + target[:, :-2]
            )
            target = 0.25 * (
                np.roll(target, -1, axis=2) + 2 * target + np.roll(target, 1, axis=2)
            )
        blend = (support * arc * 0.84)[None]
        radial[q] = (1 - blend) * radial[q] + blend * target
    # A monotone family of planes keeps every station separated. Limit
    # displacements that approach the line at which the end planes intersect.
    for fac in (1.0, 0.85, 0.65, 0.4, 0.2, 0.0):
        line = originLine + fac * (center - originLine)
        rings = line[:, :, None] + dirs * (base + fac * (radial - base))[..., None]
        rings[:, 0] = rim
        rings[:, -1] = end
        if (
            np.min((rings[:, 1:] - a) @ n) > 0
            and np.min((b - rings[:, :-1]) @ normal) > 0
        ):
            break
    else:
        raise ValueError("End-plane overlap")
    if fac == 0:
        raise ValueError("No distinct profiles")
    line[:, 0] = a
    line[:, -1] = b
    rings = rings.astype("<f4")
    line = line.astype("<f4")
    if not np.array_equal(
        rings[:, 0], np.broadcast_to(rim.astype("f"), rings[:, 0].shape)
    ):
        raise ValueError("Inlet mismatch")
    if not np.array_equal(
        rings[:, -1], np.broadcast_to(end.astype("f"), rings[:, -1].shape)
    ):
        raise ValueError("Outlet mismatch")
    if len(np.unique(rings[:, ::4, ::4].round(4).reshape(len(p), -1), axis=0)) != len(
        p
    ):
        raise ValueError("Duplicate design")
    tri, closed = tessellate()
    volume = []
    patchArea = []
    for q in np.array_split(np.arange(len(p)), 16):
        pts = np.concatenate(
            [rings[q].reshape(len(q), -1, 3), line[q][:, [0, -1]]], axis=1
        ).astype(float)
        A, B, C = (pts[:, closed] - a).transpose(2, 0, 1, 3)
        cross = np.cross(B - A, C - A)
        mag = np.linalg.norm(cross, axis=2)
        if mag.min() < 1e-7:
            raise ValueError("Degenerate face")
        patchArea.extend(
            0.5
            * mag[:, : len(tri)]
            .reshape(len(q), N - 1, M, 2)[:, :, : M // 2]
            .sum((1, 2, 3))
        )
        volume.extend(np.einsum("ijk,ijk->i", A, cross) / 6)
    if np.min(volume) <= 0:
        raise ValueError("Invalid volume")
    radialVec = rings - line[:, :, None]
    nextVec = np.roll(radialVec, -1, axis=2)
    wedges = 0.5 * (np.cross(radialVec, nextVec) * normals[:, None]).sum(-1)
    if not np.all(wedges > 0):
        raise ValueError("Folded contour")
    area = wedges.sum(-1)
    # One radial quadratic trial function on each star-shaped section.
    # The cross-section mean speed is Q / area; pressure is viscous only.
    heights = 2 * wedges / np.linalg.norm(nextVec - radialVec, axis=-1)
    K = area**2 / (8 * (wedges / heights**2).sum(-1))
    ds = np.linalg.norm(np.diff(line, axis=1), axis=-1)
    r = 3.5 / 133.322387415 / K
    loss = 0.5 * (r[:, 1:] + r[:, :-1]) * ds
    pressure = np.pad(loss[:, ::-1].cumsum(1)[:, ::-1], ((0, 0), (0, 1)))
    if not np.isfinite(pressure).all():
        raise ValueError("Bad pressure")
    checks = np.array(
        [inside(line[:, :, None] + radialVec * f) for f in (0.28, 0.63, 0.91)]
    )
    flags = ~checks.all(0)
    outside = (~checks).sum((0, 2, 3))
    rows = []
    for j in range(len(p)):
        rows.append(
            dict(
                id=j + 1,
                family=FAMILIES[family[j]],
                outside=int(outside[j]),
                path=float(ds[j].sum()),
                area=area[j].round(6).tolist(),
                pressure=pressure[j].round(9).tolist(),
                volume=float(volume[j] / 1000),
                patch=float(patchArea[j]),
                section=int(area[j].argmin()),
            )
        )
    return dict(
        start=a,
        rim=rim,
        end=end,
        rings=rings,
        flags=flags,
        centers=line,
        rows=rows,
        n=n,
        u=u,
        v=v,
        contact=contact,
        normal=normal,
        fac=fac,
    )
