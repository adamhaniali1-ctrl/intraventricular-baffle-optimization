"""Boundary-based patch loft. All spatial coordinates are millimetres in RAS.
The RV segmentation is an image-space proxy. Its interfaces are not a tissue map.
"""

import numpy as np


def choose_axes(g):
    # Compare transverse directions before routing. Favor the nearby, continuous
    # side of RV, avoiding other chamber labels in the middle of the passage.
    trials = []
    y = np.linspace(-1.22, 1.22, 167) * g.length
    center = g.start + np.linspace(0, 1, 17)[:, None] * (g.end - g.start)
    width = 0.56 * np.linspace(g.inSize, g.outSize, 17)
    for angle in np.arange(-90, 91, 15):
        a = np.deg2rad(angle)
        v = np.cos(a) * g.up + np.sin(a) * g.side
        u = np.cross(v, g.axis)
        p = (
            center[:, None]
            + np.linspace(-0.5, 0.5, 9)[:, None] * width[:, None, None] * u
        )
        ijk = np.rint((p[:, :, None] + v * y[:, None] - g.origin) / g.step).astype(int)
        label = g.labels[
            tuple(np.moveaxis(ijk.clip(0, np.array(g.labels.shape) - 1), -1, 0))
        ]
        inside = label == 2
        ids = (np.abs(y) + 1000 * ~inside).argmin(-1)
        l = np.where(
            (np.arange(len(y)) < ids[..., None]) & ~inside, np.arange(len(y)), 0
        ).max(-1)
        adj = np.take_along_axis(label, l[..., None], -1)[..., 0]
        d = y[l]
        cost = np.mean(abs(d)) / g.length + np.mean(adj[3:-3] != 0) * 0.65
        cost += np.percentile(abs(np.diff(d, axis=0)), 97) / g.length * 0.5
        cost += np.mean(abs(d[[0, -1]])) / g.length + np.sum(~inside.any(-1)) * 0.12
        trials.append((cost, angle, u, v))
    _, g.direction, g.side, g.up = min(trials, key=lambda x: x[0])


def bounds(g, poly):
    """Intersect the actual displayed RV triangles with parallel planes. In
    each plane, intersect the segments with a regular set of transverse rays.
    Only columns with a pair of crossings can support a reconstructed patch.
    """
    from vtk.util.numpy_support import vtk_to_numpy

    pts = vtk_to_numpy(poly.GetPoints().GetData()).astype(float)
    tri = vtk_to_numpy(poly.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    xyz = np.einsum("ij,kj->ik", pts - g.start, [g.axis, g.side, g.up])
    lo = xyz[tri, 0].min(1)
    hi = xyz[tri, 0].max(1)
    n = 321
    xs = np.linspace(-g.length, g.length, n)
    delta = xs[1] - xs[0]
    # Pair successive crossings in ascending ray order.
    samples = []
    for t in g.t:
        z = t * g.length
        cells = xyz[tri[(lo <= z) & (hi > z)]]
        a = cells
        b = cells[:, [1, 2, 0]]
        crosses = (a[:, :, 0] <= z) != (b[:, :, 0] <= z)
        a = a[crosses]
        b = b[crosses]
        pair = (
            a[:, 1:] + (z - a[:, 0:1]) / (b[:, 0:1] - a[:, 0:1]) * (b[:, 1:] - a[:, 1:])
        ).reshape(-1, 2, 2)
        x0, x1 = pair[:, :, 0].T
        first = np.clip(np.ceil((np.minimum(x0, x1) - xs[0]) / delta).astype(int), 0, n)
        last = np.clip(np.ceil((np.maximum(x0, x1) - xs[0]) / delta).astype(int), 0, n)
        sizes = last - first
        r = np.repeat(np.arange(len(first)), sizes)
        idx = first[r] + np.arange(len(r)) - np.repeat(np.cumsum(sizes) - sizes, sizes)
        height = pair[r, 0, 1] + (xs[idx] - x0[r]) / (x1[r] - x0[r]) * (
            pair[r, 1, 1] - pair[r, 0, 1]
        )
        order = np.lexsort((height, idx))
        idx = idx[order]
        height = height[order]
        counts = np.bincount(idx, minlength=n)
        cumulative = np.cumsum(counts) - counts
        valid = ((np.arange(len(idx)) - cumulative[idx]) % 2 == 0) & (
            counts[idx] % 2 == 0
        )
        r = np.flatnonzero(valid)
        lower = height[r]
        upper = height[r + 1]
        gap = upper - lower
        cost = (
            np.maximum(0, np.maximum(lower, -upper))
            + 0.055 * abs(lower)
            - 0.5 * np.minimum(gap, 0.21 * g.length)
        )
        cost[gap < 0.065 * g.length] = 1e6
        ids = idx[r]
        order = np.argsort(cost, kind="stable")
        j = order[np.unique(ids[order], return_index=True)[1]]
        j = j[cost[j] < 1e5]
        row = np.full((n, 2), np.nan)
        row[ids[j]] = np.column_stack((lower[j], upper[j]))
        samples.append(row)
    return xs, np.array(samples)


def constrain(g, poly):
    xs, y = bounds(g, poly)
    dx = xs[1] - xs[0]
    # Use the innermost continuous region with enough room, then limit
    # candidate widths and shift centerlines into that region. Both edges
    # take the actual height of a ray/triangle crossing, never a free offset.
    available = np.isfinite(y[:, :, 0])
    ranges = []
    for i, line in enumerate(available):
        a, b = (
            np.where(np.diff(np.r_[0, line, 0]) == 1)[0],
            np.where(np.diff(np.r_[0, line, 0]) == -1)[0] - 1,
        )
        if not len(a):
            raise ValueError("No RV support at section " + str(i + 1))
        width = xs[b] - xs[a]
        away = np.maximum(0, np.maximum(xs[a], -xs[b]))
        best = np.argmin(away - 0.22 * np.minimum(width, 0.55 * g.length))
        if b[best] - a[best] < 12:
            raise ValueError("Insufficient span at RV boundary")
        ranges.append([a[best], b[best]])
    # Conservative envelope over adjacent planes reduces edge oscillation.
    limits = np.array(ranges)
    left, right = limits.T.copy()
    for i in range(len(g.t)):
        sub = limits[max(0, i - 2) : i + 3]
        if sub[:, 1].min() - sub[:, 0].max() >= 22:
            left[i], right[i] = sub[:, 0].max(), sub[:, 1].min()
    origin = g.start + g.t[:, None] * (g.end - g.start)
    lateral = np.einsum("bik,k->bi", g.rail - origin, g.side)
    vertical = np.einsum("bik,k->bi", g.rail - origin, g.up)
    span = np.clip(np.rint(g.width / dx).astype(int), 12, right - left)
    col = np.clip(
        np.rint((lateral - xs[0]) / dx - span / 2).astype(int), left, right - span
    )
    u = np.linspace(0, 1, g.skin.shape[2])
    q = col[:, :, None] + span[:, :, None] * u
    t = np.arange(len(g.t))[None, :, None]
    i = np.floor(q).astype(int)
    j = np.ceil(q).astype(int)
    field = y[t, i] + (y[t, j] - y[t, i]) * (q - i)[..., None]
    floor, ceiling = field.transpose(3, 0, 1, 2)
    x = xs[0] + q * dx
    flat = origin[None, :, None, :] + x[..., None] * g.side
    # Relax the roof between fixed edge heights. Clamp to the image corridor.
    chord = floor[:, :, [0]] * (1 - u) + floor[:, :, [-1]] * u
    curve = 4 * u * (1 - u)
    crown = (vertical + 0.55 * g.height) - chord[:, :, len(u) // 2]
    rise = np.maximum(0.72 * g.height, 0.6 * crown + 0.4 * g.height)
    roof = chord + curve * rise[:, :, None]
    for _ in range(3):
        roof[:, 1:-1, 1:-1] = 0.5 * roof[:, 1:-1, 1:-1] + 0.125 * (
            roof[:, :-2, 1:-1]
            + roof[:, 2:, 1:-1]
            + roof[:, 1:-1, :-2]
            + roof[:, 1:-1, 2:]
        )
    gap = ceiling - floor
    minimum = curve * np.minimum(0.4 * gap, 0.50 * g.height[:, :, None])
    roof = np.clip(roof, floor + minimum, ceiling - 0.03 * gap)
    roof[:, :, [0, -1]] = floor[:, :, [0, -1]]
    if not np.all(np.isfinite(roof)) or not np.all((roof - floor)[:, :, 1:-1] > 0):
        raise ValueError("Unsupported region in RV strip")
    g.floor = (flat + floor[..., None] * g.up).astype("f")
    g.skin = (flat + roof[..., None] * g.up).astype("f")
    g.width = span * dx
    g.height = (roof - floor).max(axis=2)
    g.lumenArea = np.sum((roof - floor)[:, :, 1:-1], axis=-1) * g.width / (len(u) - 1)
    g.rail = ((g.skin + g.floor) * 0.5).mean(axis=2, dtype=float)
    g.path = np.linalg.norm(np.diff(g.rail, axis=1), axis=2).sum(1)
    g.seams = g.floor[:, :, [0, -1]].copy()
    # Labels across the RV surface may be openings rather than myocardium.
    p = g.seams - 0.86 * max(g.step) * g.up
    ijk = np.rint((p - g.origin) / g.step).astype(int)
    adj = g.labels[tuple(np.moveaxis(ijk.clip(0, np.array(g.labels.shape) - 1), -1, 0))]
    g.ambiguous = (adj != 0) & (adj != 2)
    g.jumps = np.linalg.norm(np.diff(g.seams, axis=1), axis=-1) > max(
        2.5 * max(g.step), 0.09 * g.length
    )
    topology(g)
    seam_errors(g, poly)
    # Interior samples only, to avoid treating the intended contact as a collision.
    flags = []
    for batch in np.array_split(np.arange(len(g.skin)), 12):
        flags.append(g.outside(cloud(g, batch)))
    g.flags = np.concatenate(flags)
    g.count = int(np.prod(g.flags.shape[1:]))
    g.bad = g.flags.sum(axis=(1, 2, 3))


def cloud(g, j):
    a, b = g.floor[j, ..., 1:-1, :], g.skin[j, ..., 1:-1, :]
    return (
        a[..., None, :] + (b - a)[..., None, :] * np.array([0.22, 0.55, 0.88])[:, None]
    )


def check_edges(faces, expected):
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    keys, index, count = np.unique(
        np.sort(e, axis=1), axis=0, return_inverse=True, return_counts=True
    )
    balance = np.bincount(index.ravel(), weights=np.sign(e[:, 1] - e[:, 0]))
    boundary = set(map(tuple, keys[count == 1]))
    if (count > 2).any() or np.any(balance[count == 2]) or boundary != expected:
        raise ValueError(
            "Unmatched edge, inconsistent orientation or extra opening in passage"
        )
    return len(keys)


def topology(g):
    # All candidates use this exact connectivity. There is only one copy
    # of each seam vertex. Temporary end caps are never rendered.
    n, m = g.skin.shape[1:3]
    top = np.arange(n * m).reshape(n, m)
    bottom = top.copy()
    bottom[:, 1:-1] = np.arange(n * (m - 2)).reshape(n, m - 2) + n * m
    g.faces = np.vstack([g.tri, bottom.ravel()[g.tri[:, ::-1]]])
    expected = set()
    caps = []
    for i in [0, -1]:
        a, b = top[i], bottom[i]
        loop = np.r_[a, b[-2:0:-1]]
        expected.update(tuple(sorted(pair)) for pair in zip(loop, np.roll(loop, -1)))
        for k in range(m - 1):
            for f in [(a[k], a[k + 1], b[k + 1]), (a[k], b[k + 1], b[k])]:
                if len(set(f)) == 3:
                    caps.append(f if i == 0 else f[::-1])
    g.closed = np.vstack([g.faces, caps])
    g.portEdges = expected
    edges = check_edges(g.faces, expected)
    total = n * (2 * m - 2)
    if (
        edges != total + len(g.faces)
        or total - check_edges(g.closed, set()) + len(g.closed) != 2
    ):
        raise ValueError("Unexpected passage topology")
    # Layer separation, strictly increasing station and column coordinates,
    # and identical diagonals ensure an ordered strip between the end planes.
    if not np.array_equal(g.skin[:, :, [0, -1]], g.seams):
        raise ValueError("Split seam")
    for layer in (g.skin, g.floor):
        if (
            not np.isfinite(layer).all()
            or np.any(np.diff(layer @ g.axis, axis=1) <= 0)
            or np.any(np.diff(layer @ g.side, axis=2) <= 0)
        ):
            raise ValueError("Inverted section")
    if np.any((g.skin - g.floor)[:, :, 1:-1] @ g.up <= 0):
        raise ValueError("Collapsed passage")
    g.volume = np.empty(len(g.skin))
    for j in np.array_split(np.arange(len(g.skin)), 16):
        a, b, c = (vertices(g, j)[:, g.closed].astype(float) - g.start).transpose(
            2, 0, 1, 3
        )
        normal = np.cross(b - a, c - a)
        if np.any((normal**2).sum(2) < 1e-16):
            raise ValueError("Degenerate triangle")
        g.volume[j] = np.einsum("ijk,ijk->i", a, normal) / 6
    if np.any(g.volume <= 0):
        raise ValueError("Invalid enclosed test volume")
    g.offset = np.linalg.norm(g.rail[:, [0, -1]] - np.array([g.start, g.end]), axis=-1)


def vertices(g, j):
    return np.concatenate(
        [
            g.skin[j].reshape(g.skin[j].shape[:-3] + (-1, 3)),
            g.floor[j, ..., 1:-1, :].reshape(g.floor[j].shape[:-3] + (-1, 3)),
        ],
        axis=-2,
    )


def loop(g, j, i):
    return np.vstack([g.skin[j, i], g.floor[j, i, -2::-1]])


def seam_errors(g, poly):
    # Check all distinct edge endpoints and midpoints on the original surface.
    import vtk

    d = vtk.vtkImplicitPolyDataDistance()
    d.SetInput(poly)

    def error(p):
        pts, inv = np.unique(p.reshape(-1, 3), axis=0, return_inverse=True)
        dist = np.array([abs(d.EvaluateFunction(q)) for q in pts])
        return dist[inv].reshape(p.shape[:-1])

    g.vertexError = error(g.seams)
    g.midError = error((g.seams[:, 1:] + g.seams[:, :-1]) * 0.5)
    if g.vertexError.max() > 0.001:
        raise ValueError("Seam vertex lost RV contact")
    g.jumps |= g.midError > 0.5 * max(g.step)
    g.jumpCount = g.jumps.sum((1, 2))
