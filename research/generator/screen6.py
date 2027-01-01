from rim6 import *
from grids import grid, grids, routes
from concurrent.futures import ProcessPoolExecutor


def screen(k):
    v, t = wall(field(k))
    tile = np.load("tiles/" + k + ".npz")
    raw = wall(field(tile["raw"]))[0]
    shift = raw[:, 2] - v[:, 2]
    mm = json.loads(str(tile["meta"]))["mm_per_unit"]
    qs = mapped(k)
    # Induce one flow profile per port by integrating a uniform load over its footprint.
    d = 8
    x, y = (np.indices((112, 112)) + 0.5) / d
    openings = np.stack([inside(x, y, q) for q in qs])
    active = openings.sum(axis=2)
    active = active / active.sum(1)[:, None]
    active = active - ((abs(x[:, 0] - 11) < 1.5) / 24)
    fraction = (np.cumsum(active, axis=1) - 0.5 * active) ** 2
    rows = []
    prior = old(k)
    tested = {r["id"] for r in prior}
    options = qualified(read(Path("cases") / k / "audit.csv"))
    alt = {a: mapped(k, a) for a in [45, 90, 135, 180, 225, 270, 315]}
    for r in options:
        j = r["id"]
        s = plans(k)[j]
        f, loop, z = lift(v, t, s)
        certify(v, f, loop, z)
        gap = sample(z, x, y)
        score = np.sum(fraction / np.maximum((gap**3).sum(axis=1), 1.0e-10), axis=1)
        if not np.isfinite(score).all():
            raise ArithmeticError("invalid score")
        scores = np.array([margins(s, q) for q in qs])
        # Counterfactual wall audit only. Never move the seam to hide a discrepancy.
        interior = np.flatnonzero(z > 0)
        valid = scores[:, 1] > 0
        row = dict(
            key=k,
            id=j,
            prior=j in tested,
            projected_min=scores[:, 0].min(),
            buffer_min=scores[:, 1].min(),
            count=int(valid.sum()),
            primary=score[0],
            worst=score.max() if valid.all() else None,
            peak_seam_mm=mm * abs(shift[loop]).max(),
            rms_seam_mm=mm * np.mean(shift[loop] ** 2) ** 0.5,
            penetrations=int((shift[interior] >= z[interior]).sum()),
            max_overlap_mm=mm * max(0, (shift[interior] - z[interior]).max()),
            area=r["area"],
            room=r["B"],
            strain=r["strain_proxy"],
            stitch=r["stitch"],
            extra=False,
        )
        rows.append(row)
    # No scenario weights. Search at two pre-existing floors for space left to B.
    available = [a for a in rows if a["count"] == 23 and not a["prior"]]
    anchors = [a for a in rows if a["prior"]]
    bmax = max(a["room"] for a in anchors)
    bmid = np.median([a["room"] for a in anchors])
    gs = [grid(v, *g) for g in grids]
    selected = []
    for floor in [bmax, bmid]:
        pool = sorted(
            (a for a in available if a["room"] >= floor and not a["extra"]),
            key=lambda a: (a["worst"], a["peak_seam_mm"], a["area"]),
        )
        for a in pool:
            s = plans(k)[a["id"]]
            if any(np.array_equal(s, plans(k)[j]) for j in tested):
                continue
            f, loop, z = lift(v, t, s)
            if not all(all(routes(g, z)[0]) for g in gs):
                continue
            a["extra"] = True
            tested.add(a["id"])
            selected.append(a["id"])
            break
    rotation = []
    for j in sorted(tested):
        for angle, rims in [(0, qs), *alt.items()]:
            gaps = np.array([margins(plans(k)[j], q) for q in rims])
            rotation.append(
                dict(
                    key=k,
                    id=j,
                    angle=angle,
                    covered=int((gaps[:, 0] > 0).sum()),
                    buffered=int((gaps[:, 1] > 0).sum()),
                    min_gap=gaps[:, 0].min(),
                    min_buffer=gaps[:, 1].min(),
                )
            )
    print(
        k,
        len(rows),
        sum(a["count"] == 23 for a in rows),
        selected,
        sum(a["penetrations"] > 0 for a in rows),
        flush=True,
    )
    return rows, rotation


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as p:
        out = list(p.map(screen, studies))
    csvwrite("screen.csv", sum([x[0] for x in out], []))
    csvwrite("rotations.csv", sum([x[1] for x in out], []))
    csvwrite("outlines.csv", sum([data(k)[1] for k in studies], []))
