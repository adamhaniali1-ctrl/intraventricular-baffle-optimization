"""Precompute a mask-guided placement for each demonstration profile."""

import gzip
import json
import numpy as np
from . import candidates as c
from .imaging import Studies, ROOT


def sweep(f, params, offsets):
    start, end, outward, across, length = f
    center, w, h = params
    t = c.T[:, None]
    bend = np.sin(np.pi * t)
    out = offsets[:, 0, None, None]
    side = offsets[:, 1, None, None]
    path = (
        start
        + (end - start) * t
        + bend * ((0.15 * length + out) * outward + (center[:, None] + side) * across)
    )
    # Reduce section tilt if the inner edge reverses on a tight bend.
    tangent = c.unit(np.gradient(path, axis=1))
    axis = c.unit(end - start)
    skin = np.empty((len(offsets), len(c.T), len(c.U), 3))
    todo = np.arange(len(offsets))
    for mix in (1.0, 0.75, 0.5, 0.25, 0.0):
        normal = c.unit(mix * tangent[todo] + (1 - mix) * axis)
        lat = c.unit(np.cross(outward, normal))
        high = c.unit(np.cross(normal, lat))
        trial = (
            path[todo, :, None, :]
            + (w[:, None] * c.U)[..., None] * lat[:, :, None, :]
            + (h[:, None] * (0.55 - c.U**2))[..., None] * high[:, :, None, :]
        )
        skin[todo] = trial
        step = np.diff(trial, axis=1)
        advance = np.einsum("bijk,bik->bij", step, normal[:, :-1] + normal[:, 1:])
        todo = todo[(advance <= 0.02 * length / 60).any((1, 2))]
        if not len(todo):
            break
    return path, skin


def parts(f, item):
    if "depth" in item:
        from .complex7 import batch

        path, skin = batch(f, np.array([item["params"] + [item["depth"]]]))
    else:
        path, skin = sweep(f, np.array(item["params"]), np.array([item["shift"]]))
    yield from c.surface_parts(f, path[0], skin[0])


def outside(pts, mask, spacing):
    q = np.floor(pts / spacing + 0.5).astype(int)
    valid = ((q >= 0) & (q < mask.shape)).all(-1)
    return ~valid | (
        mask[tuple(np.moveaxis(np.clip(q, 0, np.array(mask.shape) - 1), -1, 0))] != 2
    )


def fit_case(m, mask):
    f = c.frame(m, mask)
    start, end, outward, across, length = f
    offsets = np.array(
        sorted(
            [(i, j) for i in range(-2, 3) for j in range(-2, 3)],
            key=lambda p: p[0] ** 2 + p[1] ** 2,
        )
    ) * (0.055 * length)
    samples = c.PchipInterpolator(np.linspace(0, 1, 21), c.PROFILES, axis=2)(c.T) * (
        length / 40
    )
    items = []
    triangles = c.grid(len(c.T), len(c.U))
    for i, params in enumerate(samples):
        path, skin = sweep(f, params, offsets)
        bad = outside(skin[:, 6:55], mask, m["spacing"]).sum((1, 2))
        j = int(np.argmin(bad))
        a, b, d = skin[j].reshape(-1, 3)[triangles].transpose(1, 0, 2)
        area = np.linalg.norm(np.cross(b - a, d - a), axis=1).sum() * 0.5
        items.append(
            dict(
                id=int(c.IDS[i]),
                width=round(float(2 * params[1].max()), 1),
                height=round(float(params[2].max()), 1),
                area=round(float(area), 1),
                before=int(bad[0]),
                bad=int(bad[j]),
                shift=offsets[j].tolist(),
                params=params.tolist(),
            )
        )
    return dict(
        items=items,
        picks=c.PICKS,
        start=start.tolist(),
        end=end.tolist(),
        normal=outward.tolist(),
        across=across.tolist(),
        length=float(length),
        colors=c.COLORS + [[255, 67, 82], [246, 252, 255]],
    )


def read(key):
    with gzip.open(ROOT / "anatomy" / (key + ".fit.gz"), "rt") as inp:
        return json.load(inp)


if __name__ == "__main__":
    s = Studies(ROOT)
    for key in ["hv0", "hv25", "hv35"]:
        m, _, mask = s.load(key)
        result = fit_case(m, mask)
        with gzip.open(
            ROOT / "anatomy" / (key + ".fit.gz"), "wt", compresslevel=5
        ) as out:
            json.dump(result, out, separators=(",", ":"), allow_nan=False)
        items = result["items"]
        print(
            key,
            len(items),
            sum(p["bad"] < p["before"] for p in items),
            [(items[j]["before"], items[j]["bad"]) for j in c.PICKS],
            flush=True,
        )
