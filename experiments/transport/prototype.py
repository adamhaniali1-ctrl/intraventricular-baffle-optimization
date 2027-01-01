"""Synthetic research benchmark only. No patient inputs, no physical flow model.
Imported by the Stage 4 benchmarks. Requires NumPy and SciPy.
"""

import time, json, itertools
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_flow, breadth_first_order
from scipy.ndimage import distance_transform_edt, binary_dilation

X, Y, Z = 15, 15, 6
shape = X, Y, Z
idx = np.arange(X * Y * Z, dtype=np.int32).reshape(shape)
N = idx.size
src, dst = N, N + 1
pairs = [
    (
        np.take(idx, range(n - 1), axis=i).ravel(),
        np.take(idx, range(1, n), axis=i).ravel(),
    )
    for i, n in enumerate(shape)
]
U, V = map(np.concatenate, zip(*pairs))
x, y = np.indices((X, Y))


def ports(offset):
    return idx[2:5, 6 + offset : 9 + offset, 0].ravel(), idx[10:13, 6:9, 0].ravel()


Pports = idx[:, 0, :].ravel(), idx[:, -1, :].ravel()


def chamber(kind):
    roof = np.full((X, Y), Z)
    blocked = np.zeros((X, Y), bool)
    if kind == "guard":
        blocked[6:9, :5] = True
    elif kind == "shelf":
        roof[5:10, 3:9] = 3
        blocked[6:9, 3:6] = True
    elif kind == "waist":
        roof[6:9, :] = 3
        roof[6:9, 3:8] = 2
        blocked[7, 10:] = True
    elif kind == "blocked":
        blocked[7, :] = True
    return roof, blocked


def generate():
    # Radius at the VSD, waist and outlet. A sliding midline and three arch controls.
    # Adjacent cross sections must overlap at all occupied levels. This
    # prevents diagonal-only contacts in the graph of our stepped height field.
    templates = {}
    t = np.clip((x - 3) / 8, 0, 1)
    for left, mid, right, bow in itertools.product(
        range(2, 5), range(1, 5), range(2, 5), range(-3, 4)
    ):
        center = 7 + np.rint(bow * np.sin(t * np.pi)).astype(int)
        radius = np.rint(np.interp(x, [3, 7, 11], [left, mid, right])).astype(int)
        d = np.abs(y - center)
        inside = (x >= 1) & (x <= 13) & (d <= radius)
        if inside[:, [0, -1]].any():
            continue
        for h, arch, lean in itertools.product(range(1, 6), [0, 1, 2], [-1, 0, 1]):
            peak = h + lean * (2 * t - 1)
            height = np.clip(np.rint(peak - arch * (d / (radius + 0.5)) ** 2), 1, 5)
            H = np.where(inside, height, 0).astype("int8")
            # Adjacent interval overlaps can be checked at each level by
            # excluding checkerboard 2x2 configurations at a vertical edge.
            a, b, c, e = H[:-1, :-1], H[1:, :-1], H[:-1, 1:], H[1:, 1:]
            if (np.minimum(a, e) > np.maximum(b, c)).any() or (
                np.minimum(b, c) > np.maximum(a, e)
            ).any():
                continue
            templates.setdefault(H.tobytes(), H)
    return np.array(list(templates.values()))


def screen(H, roof, blocked, offsets):
    req = np.zeros(roof.shape, bool)
    for d in offsets:
        for port in ports(d):
            req.ravel()[port // Z] = True
    # One cell buffer in the four horizontal directions around both ports.
    req = binary_dilation(req)
    valid = (
        np.all(H[:, req] > 0, axis=1)
        & ~np.any(H[:, blocked] > 0, axis=1)
        & np.all(H < roof, axis=(1, 2))
    )
    return np.flatnonzero(valid)


def surface(H):
    # unit area per exposed face between the two labels.
    return (H > 0).sum((1, 2)) + sum(
        np.abs(np.diff(H, axis=i)).sum((1, 2)) for i in (1, 2)
    )


def evaluate(label, ends, witness=False):
    # Face connections have capacity one. Source and sink are wired to the
    # respective openings with unit capacity per port face.
    srcpts, dstpts = ends
    assert label[srcpts].all() and label[dstpts].all()
    ok = label[U] & label[V]
    u, v = U[ok], V[ok]
    rows = np.concatenate([u, v, np.full_like(srcpts, src), dstpts])
    cols = np.concatenate([v, u, srcpts, np.full_like(dstpts, dst)])
    g = csr_matrix(
        (np.ones(rows.size, dtype=np.int32), (rows, cols)), shape=(N + 2, N + 2)
    )
    result = maximum_flow(g, src, dst)
    value = int(result.flow_value)
    if not witness:
        return value
    residual = g - result.flow
    residual.eliminate_zeros()
    reach = np.zeros(N + 2, bool)
    reach[
        breadth_first_order(residual, src, directed=True, return_predecessors=False)
    ] = True
    assert not reach[dst]
    side = reach[:N].copy()
    # Lift each residual cut to a partition of the entire fixed grid.
    # Only inactive cells may change side. Candidate-independent terminal links
    # are included below even when a port is itself the bottleneck.
    nearest = distance_transform_edt(
        ~label.reshape(shape), return_distances=False, return_indices=True
    )
    ext = side.reshape(shape)[tuple(nearest)].ravel()
    out = []
    for bits in [side, ext, side | (~label)]:
        crossing = bits[U] != bits[V]
        constant = int((~bits[srcpts]).sum() + bits[dstpts].sum())
        i, j = U[crossing], V[crossing]
        assert constant + int((label[i] & label[j]).sum()) == value
        out.append((i, j, constant))
    return value, out


def pulmonary(mask):
    return tuple(port[mask[port]] for port in Pports)


def solve(H, roof, offsets=(0, -1, 1), target=60, mode="both"):
    # Denominators are 9 and target. Compare integer numerators over 9*target.
    # Prioritize smaller interface area and then lower bank index for ties.
    start = time.perf_counter()
    areas = surface(H)
    mask = (np.arange(Z) < roof[..., None]).ravel()
    A = (np.arange(Z) < H[..., None]).reshape(len(H), -1)
    P = mask & ~A
    scales = [target] * len(offsets) + [9]
    checks = [(A, ports(d)) for d in offsets] + [(P, pulmonary(mask))]
    upper = np.full(len(H), target * 9)
    tested = np.zeros(len(H), bool)
    measured = np.zeros(len(H), int)
    records = []
    wcount = 0
    while True:
        avail = np.flatnonzero(~tested)
        if not len(avail):
            break
        best = avail[np.lexsort((areas[avail], -upper[avail]))[0]]
        if records:
            pool = np.flatnonzero(tested)
            winner = pool[np.lexsort((areas[pool], -measured[pool]))[0]]
            if (-measured[winner], areas[winner], winner) <= (
                -upper[best],
                areas[best],
                best,
            ):
                break
        tested[best] = True
        caps = []
        prev = int(upper[best])
        for (M, ends), scale in zip(checks, scales):
            val, cuts = evaluate(M[best], ends, True)
            caps.append(val)
            for i, j, c0 in {"both": cuts[:2], "raw": cuts[:1], "mirror": cuts[::2]}[
                mode
            ]:
                if val * scale >= target * 9:
                    continue
                bounds = (c0 + (M[:, i] & M[:, j]).sum(axis=1)) * scale
                upper = np.minimum(upper, bounds)
                wcount += 1
        measured[best] = min(v * q for v, q in zip(caps, scales))
        assert upper[best] == measured[best]
        records.append(
            [
                int(best),
                caps,
                int(measured[best]),
                int(areas[best]),
                prev,
                int(upper.max()),
            ]
        )
    pick = min(records, key=lambda r: (-r[2], r[3], r[0]))
    return dict(
        idx=pick[0],
        caps=pick[1],
        score=pick[2],
        area=pick[3],
        n=len(records),
        cuts=wcount,
        trace=records,
        seconds=round(time.perf_counter() - start, 4),
    )


def exhaustive(H, roof):
    start = time.perf_counter()
    mask = (np.arange(Z) < roof[..., None]).ravel()
    vals = []
    for h in H:
        A = (np.arange(Z) < h[..., None]).ravel()
        vals.append(
            [evaluate(A, ports(d)) for d in (0, -1, 1)]
            + [evaluate(mask & ~A, pulmonary(mask))]
        )
    return np.array(vals), round(time.perf_counter() - start, 4)
