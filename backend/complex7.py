"""Rebuild the HVSMR 034 geometry ensemble. No clinical landmarks or labels are inferred."""

import gzip, json
import numpy as np
from scipy import ndimage as nd
from .imaging import ROOT, Studies
from . import candidates as c, fit


def junction(mask, step, other):
    # Use the dominant touching region, with all distances in physical mm.
    conn = (mask == 2) & nd.binary_dilation(mask == other)
    cc, _ = nd.label(conn, np.ones((3,) * 3))
    xyz = np.argwhere(cc == 1 + np.bincount(cc.ravel())[1:].argmax()) * step
    dims = (
        4 * np.linalg.svd(xyz - xyz.mean(0), compute_uv=False)[:2] / np.sqrt(len(xyz))
    )
    return np.sqrt(dims.prod())


def batch(f, params):
    s, e, n, u, L = f
    t = c.T[None, :, None]
    lat, w, h, dep = [params[:, k, :, None] for k in range(4)]
    path = s + t * (e - s) + np.sin(np.pi * t) * (dep * n + lat * u)
    axis = c.unit(e - s)
    tangent = c.unit(np.gradient(path, axis=1))
    skins = np.empty((len(params), 61, 31, 3))
    todo = np.arange(len(params))
    for mix in (1, 0.75, 0.5, 0.25, 0):
        normal = c.unit(tangent[todo] * mix + (1 - mix) * axis)
        left = c.unit(np.cross(n, normal))
        high = c.unit(np.cross(normal, left))
        skins[todo] = (
            path[todo, :, None, :]
            + (w[todo] * c.U)[..., None] * left[:, :, None, :]
            + (h[todo] * (0.55 - c.U**2))[..., None] * high[:, :, None, :]
        )
        advance = np.einsum(
            "bijk,bik->bij",
            np.diff(skins[todo], axis=1),
            normal[:, :-1] + normal[:, 1:],
        )
        todo = todo[(advance <= 0.02 * L / 60).any((1, 2))]
        if not len(todo):
            break
    return path, skins


def outlines(mask, step):
    # Boundary traces are visual aids. Preserve 3D relief of label contacts.
    rings = []
    for other in [4, 6]:
        conn = (mask == 2) & nd.binary_dilation(mask == other)
        cc, _ = nd.label(conn, np.ones((3,) * 3))
        points = np.argwhere(cc == 1 + np.bincount(cc.ravel())[1:].argmax()) * step
        xy = points - points.mean(0)
        axes = np.linalg.svd(xy, full_matrices=False)[2][:2]
        u, v = np.einsum("ij,kj->ki", xy, axes)
        theta = np.arctan2(v, u)
        r = np.hypot(u, v)
        loop = []
        for angle in np.linspace(-np.pi, np.pi, 64, endpoint=False):
            score = r * np.exp(7 * (np.cos(theta - angle) - 1))
            loop.append(points[np.argsort(score)[-3:]].mean(0))
        ring = nd.gaussian_filter1d(np.array(loop), 1.3, axis=0, mode="wrap")
        rings.append(np.vstack([ring, ring[0]]).tolist())
    return rings


def build():
    m, _, mask = Studies(ROOT).load("hv34")
    f = c.frame(m, mask)
    s, e, n, u, L = f
    step = np.array(m["spacing"])
    a, b = [junction(mask, step, k) for k in (1, 5)]
    rng = np.random.default_rng(3407)
    t = c.T
    z = np.cos(np.pi * t)
    y = np.sin(np.pi * t)

    def draw(lo, hi):
        return rng.uniform(lo, hi, (24576, 1))

    # Shared end spans. Vary the direction, timing and size of bends independently.
    lat = draw(-14, 9) + draw(-9, 9) * z + draw(-4, 4) * (2 * z * z - 1)
    depth = draw(-4, 16) + draw(-5, 9) * z + draw(-3, 3) * (2 * z * z - 1)
    span = 0.61 * (a * (1 - t) + b * t)
    w = span * (1 + y * (draw(-0.34, 0.60) + draw(-0.32, 0.32) * z)) / 2
    h = span * (0.47 + y * (draw(-0.18, 0.37) + draw(-0.22, 0.22) * z))
    proposals = np.stack([lat, w, h, depth], axis=1)
    parts = []
    vectors = []
    counts = []
    for p in np.array_split(proposals, 384):
        path, skin = batch(f, p)
        flags = fit.outside(skin[:, 6:55], mask, step).sum((1, 2))
        # Also sample the open chord, so an empty arch alone cannot earn a pass.
        base = (
            skin[:, :, 0, None]
            + (skin[:, :, -1, None] - skin[:, :, 0, None])
            * np.linspace(0, 1, 13)[None, None, :, None]
        )
        floor = fit.outside(base[:, 6:55], mask, step).sum((1, 2))
        descriptors = skin[:, 5:60:5, ::5].reshape(len(p), -1)
        vectors.extend(descriptors)
        counts.extend(flags)
        parts.extend(floor)
    vectors = np.array(vectors)
    flags = np.array(counts)
    cost = flags + np.array(parts)
    pool = np.flatnonzero(cost <= max(0, np.partition(cost, 319)[319]))
    print("Jointly clear", sum(cost == 0), "pool", len(pool), "limit", cost[pool].max())

    # Furthest-point sampling at matched surface positions. Begin with the most
    # separated pair of a two-sweep search among the lowest-mismatch proposals.
    def dist(i):
        return ((vectors[pool] - vectors[i]) ** 2).mean(1)

    good = np.flatnonzero(cost[pool] == cost.min())
    i = pool[good[np.argmax(dist(pool[good[0]])[good])]]
    picks = [int(i)]
    d = dist(i)
    for k in range(319):
        scores = d / (1 + cost[pool] / 15)
        j = (
            pool[good[scores[good].argmax()]]
            if k < 5 and len(good) >= 6
            else pool[scores.argmax()]
        )
        picks.append(int(j))
        d = np.minimum(d, dist(j))
    assert len(set(picks)) == 320
    items = []
    for k, i in enumerate(picks):
        lat, w, h, depth = proposals[i]
        path, skin = batch(f, proposals[i : i + 1])
        triangles = c.grid(61, 31)
        A, B, C = skin.reshape(-1, 3)[triangles].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(B - A, C - A), axis=1).sum() / 2
        items.append(
            dict(
                id=7001 + k,
                params=[lat.tolist(), w.tolist(), h.tolist()],
                depth=depth.tolist(),
                width=2 * w.max(),
                height=h.max(),
                area=area,
                before=int(flags[i]),
                bad=int(flags[i]),
                baseOutside=int(parts[i]),
                shift=[0, 0],
            )
        )
        if k < 6:
            print(
                k + 7001,
                "midpoint",
                path[0, 30].round(1),
                "width",
                round(2 * w.max(), 1),
                "area",
                round(area),
                "outside",
                flags[i],
            )
    data = dict(
        items=items,
        picks=list(range(6)),
        start=s.tolist(),
        end=e.tolist(),
        length=L,
        across=u.tolist(),
        normal=n.tolist(),
        advanced=True,
        openings=outlines(mask, step),
        clear=int(sum(cost == 0)),
        junctions=[a, b],
        colors=c.COLORS + [[255, 67, 82], [246, 252, 255]],
    )
    with gzip.GzipFile(ROOT / "anatomy/hv34.fit.gz", "wb", mtime=0) as stream:
        stream.write(json.dumps(data, allow_nan=False, separators=(",", ":")).encode())


if __name__ == "__main__":
    build()
