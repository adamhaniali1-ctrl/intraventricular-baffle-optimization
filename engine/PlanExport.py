"""Offline review bundle. Vector output without any optional Slicer packages."""

from pathlib import Path
import csv, json, tempfile, shutil, os
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray


def flatPattern(p):
    # Seed with arc lengths across each strip. Relax horizontal and vertical
    # lengths and both diagonals with common row ordinates. Increasing x and y
    # guarantee non-overlapping strips. Always report residual edge distortion.
    p = p.astype(float)
    arc = np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), axis=1)
    x = np.pad(arc, ((0, 0), (1, 0))) - 0.5 * arc[:, [-1]]
    y = np.r_[
        0.0, np.cumsum(np.mean(np.linalg.norm(np.diff(p, axis=0), axis=2), axis=1))
    ]
    edges = []
    for i, j in ((0, 1), (1, 0), (1, 1), (1, -1)):
        a = (slice(None, -i or None), slice(max(0, -j), -max(0, j) or None))
        b = (slice(i, None), slice(max(0, j), min(0, j) or None))
        edges.append((a, b, np.linalg.norm(p[b] - p[a], axis=2)))
    scale = np.zeros(p.shape[:2])
    for a, b, goal in edges:
        scale[a] += 1 / goal**2
        scale[b] += 1 / goal**2

    def evaluate(x, y):
        uv = np.stack((x, np.broadcast_to(y[:, None], x.shape)), axis=2)
        grad = np.zeros_like(uv)
        error = []
        for a, b, goal in edges:
            d = uv[b] - uv[a]
            length = np.linalg.norm(d, axis=2)
            delta = length - goal
            error.append((delta / goal).ravel())
            step = d * (delta / length / goal**2)[..., None]
            grad[b] += step
            grad[a] -= step
        return uv, grad, np.abs(np.concatenate(error))

    for t in range(240):
        uv, grad, _ = evaluate(x, y)
        nx = x - 0.8 * grad[:, :, 0] / scale
        ny = y - 0.8 * grad[:, :, 1].sum(1) / scale.sum(1)

        # Each endpoint may move by at most 45% of the nearest gap.
        # Avoid freezing an entire strip when a single edge is compressed.
        def limit(old, step):
            diff = 0.45 * np.diff(old, axis=-1)
            margin = np.pad(
                diff, [(0, 0)] * (diff.ndim - 1) + [(1, 1)], constant_values=np.inf
            )
            return old + np.clip(step, -margin[..., :-1], margin[..., 1:])

        x = limit(x, nx - x)
        y = limit(y, ny - y)
    uv, grad, error = evaluate(x, y)
    if (
        not np.isfinite(uv).all()
        or np.any(np.diff(x, axis=1) <= 0)
        or np.any(np.diff(y) <= 0)
    ):
        raise ValueError("Cannot flatten this patch")
    return uv, 100 * np.percentile(error, [50, 95, 100])


INK = "152F43"
GRAY = "506777"
LIGHT = "D9E4EA"
A = "AD570B"
B = "007D76"
ALERT = "A43A20"
MM = 72 / 25.4


def rgb(c):
    return " ".join("%.4f" % (int(c[i : i + 2], 16) / 255) for i in (0, 2, 4))


class Page:
    def __init__(self, g, title, number):
        self.ops = []
        self.text(
            16, 17, "VSD  /  BAFFLE PLANNING     +     STUDY " + g.key, 9, B, True
        )
        self.text(142, 17, "RESEARCH DEMO     /     %02d" % number, 9, ALERT, True)
        self.line([(16, 22), (194, 22)], LIGHT)
        self.text(16, 35, title, 23, INK, True)
        self.line([(16, 275), (194, 275)], LIGHT)
        self.text(
            16,
            282,
            "HVSMR-2.0    /    " + g.source + " estimate    /    Stage 5",
            9,
            GRAY,
        )
        self.text(142, 282, "NOT FOR CLINICAL USE", 9, ALERT, True)

    def text(self, x, y, s, size=10, c=INK, bold=False):
        s = (
            str(s)
            .replace(chr(92), chr(92) * 2)
            .replace("(", chr(92) + "(")
            .replace(")", chr(92) + ")")
        )
        self.ops.append(
            "BT /F%d %g Tf %s rg %.4f %.4f Td (%s) Tj ET"
            % (2 if bold else 1, size, rgb(c), x * MM, (297 - y) * MM, s)
        )

    def line(self, points, c=INK, width=0.3):
        path = " ".join(
            "%.4f %.4f %s" % (x * MM, (297 - y) * MM, "l" if i else "m")
            for i, (x, y) in enumerate(points)
        )
        self.ops.append("%s RG %.3f w %s S" % (rgb(c), width * MM, path))

    def box(self, x, y, w, h, c):
        self.ops.append(
            "%s rg %.3f %.3f %.3f %.3f re f"
            % (rgb(c), x * MM, (297 - y - h) * MM, w * MM, h * MM)
        )


def writePDF(path, pages):
    objs = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Count %d /Kids [%s] >>"
        % (len(pages), " ".join("%d 0 R" % (5 + 2 * i) for i in range(len(pages)))),
    ]
    for face in ("Helvetica", "Helvetica-Bold"):
        objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /" + face + " >>")
    for page in pages:
        stream = "1 J 1 j\n" + "\n".join(page.ops) + "\n"
        objs.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.4f %.4f] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents %d 0 R >>"
            % (210 * MM, 297 * MM, len(objs) + 2)
        )
        objs.append(
            "<< /Length %d >>\nstream\n%sendstream"
            % (len(stream.encode("ascii")), stream)
        )
    with path.open("wb") as out:
        out.write(b"%PDF-1.4\n")
        offsets = []
        for i, obj in enumerate(objs, 1):
            offsets.append(out.tell())
            out.write(("%d 0 obj\n%s\nendobj\n" % (i, obj)).encode("ascii"))
        xref = out.tell()
        out.write(
            (
                "xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
                + "".join("%010d 00000 n \n" % i for i in offsets)
                + "trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                % (len(objs) + 1, xref)
            ).encode("ascii")
        )


def patternPage(g, j, slot):
    uv, errors = flatPattern(g.skin[j])
    page = Page(
        g, "Patch study   /   %s   #%03d" % (slot, j + 1), 1 if slot == "A" else 2
    )
    page.text(
        16,
        44,
        "Approximate flattening of the proposed sheet. For paper demonstration only.",
        11,
        ALERT,
        True,
    )
    a, b = uv.min((0, 1)), uv.max((0, 1))
    if max(b - a) > 130:
        raise ValueError("Pattern exceeds available A4 space")
    uv = uv - (a + b) / 2 + [105, 128]
    for k in range(-7, 8):
        page.line([(35, 128 + k * 10), (175, 128 + k * 10)], LIGHT, 0.12)
        page.line([(105 + k * 10, 58), (105 + k * 10, 198)], LIGHT, 0.12)
    page.text(87, 55, "VSD SIDE", 9, B, True)
    page.text(87, 205, "AORTIC SIDE", 9, A, True)
    for k in (0, -1):
        page.line(uv[:, k], INK, 0.26)
    page.line(uv[0], B, 0.36)
    page.line(uv[-1], A, 0.36)
    for k in (12, 24, 36):
        page.line(uv[k], GRAY, 0.12)
    page.line([(16, 219), (66, 219)], INK, 0.4)
    for i in range(6):
        page.line([(16 + 10 * i, 217), (16 + 10 * i, 221)], INK, 0.4)
    page.text(
        73, 220, "50 mm check bar   /   Print A4 at 100%, no scaling", 10, INK, True
    )
    page.text(
        16,
        233,
        "Flat bounds    %.1f x %.1f mm     /     3D patch area    %.1f mm2"
        % (*(b - a), g.area[j]),
        11,
        INK,
        True,
    )
    page.text(
        16,
        243,
        "Absolute edge distortion     Median %.1f%%     95th percentile %.1f%%     Maximum %.1f%%"
        % tuple(errors),
        10,
    )
    if errors[2] > 50:
        page.text(
            16,
            211,
            "Large local distortion. Inspect the original 3D geometry.",
            10,
            ALERT,
            True,
        )
    page.text(
        16,
        254,
        "Curvature causes length changes when the sheet is flattened. Thin lines mark quarter sections.",
        10,
        GRAY,
    )
    page.text(
        16,
        262,
        "No seam allowance, material mechanics or verified attachment. Do not use as a cutting guide.",
        10,
        ALERT,
        True,
    )
    return page


def comparison(m, ranks):
    g = m.g
    ids = [g.a, g.b]
    page = Page(g, "Candidate comparison", 1)
    page.text(
        16,
        45,
        "%.1f mL/s assumed steady flow    /    %s    /    %d%% loss weight for weighted rank"
        % (m.rate, ranks[m.mode], m.weight),
        10,
        GRAY,
    )
    for x, c, j, slot in zip((94, 147), (A, B), ids, "AB"):
        page.text(x, 58, "%s   #%03d" % (slot, j + 1), 13, c, True)
    rows = [
        ("Rank in current list", lambda j: str(m.place.get(j, "excluded"))),
        ("Viscous loss (mmHg)", lambda j: "%.4f" % m.loss[j]),
        ("Peak section mean (m/s)", lambda j: "%.3f" % m.peak[j]),
        ("Passage volume (mL)", lambda j: "%.3f" % m.ml[j]),
        ("Smallest section (mm2)", lambda j: "%.2f" % g.lumenArea[j].min()),
        ("Patch area (mm2)", lambda j: "%.1f" % g.area[j]),
        ("Outside RV samples", lambda j: "%d / %d" % (g.bad[j], g.count)),
        ("Edge sites near other labels", lambda j: "%d / 98" % g.ambiguous[j].sum()),
        ("Largest midpoint gap (mm)", lambda j: "%.3f" % g.midError[j].max()),
        ("End offsets (mm)", lambda j: "%.2f / %.2f" % tuple(g.offset[j])),
    ]
    for k, (name, fmt) in enumerate(rows):
        y = 68 + 8 * k
        page.line([(16, y - 5.5), (194, y - 5.5)], LIGHT, 0.18)
        page.text(16, y, name, 10)
        for x, j in zip((94, 147), ids):
            page.text(x, y, fmt(j), 10, INK, True)
    page.text(16, 155, "Viscous loss vs. passage volume", 14, INK, True)
    page.text(
        16,
        163,
        "%d designs in list    /    %d on trade-off frontier    /    Gray shows all distinct designs"
        % (len(m.order), m.front.sum()),
        9,
        GRAY,
    )
    x = 33 + 152 * normalizeAll(m.ml, g.unique)
    y = 217 - 43 * normalizeAll(m.loss, g.unique)
    page.line([(33, 171), (33, 217), (188, 217)], GRAY, 0.25)
    page.text(16, 175, "%.3f" % m.loss[g.unique].max(), 8, GRAY)
    page.text(16, 217, "%.3f" % m.loss[g.unique].min(), 8, GRAY)
    page.text(33, 223, "%.3f" % m.ml[g.unique].min(), 8, GRAY)
    page.text(173, 223, "%.3f" % m.ml[g.unique].max(), 8, GRAY)
    page.text(77, 225, "Passage volume (mL)", 9, GRAY)
    page.text(16, 169, "mmHg", 8, GRAY)
    for j in g.unique:
        page.box(x[j] - 0.4, y[j] - 0.4, 0.8, 0.8, "ABBCC9")
    for j in np.flatnonzero(m.front):
        page.box(x[j] - 0.55, y[j] - 0.55, 1.1, 1.1, INK)
    for j, c in zip(ids, [A, B]):
        page.box(x[j] - 1, y[j] - 1, 2, 2, c)
    page.text(16, 236, "Model limits", 12, ALERT, True)
    page.text(
        16,
        244,
        "Section-wise viscous model, viscosity 3.5 mPa s, zero outlet reference. No pulsatility, inertia,",
        10,
    )
    page.text(
        16,
        251,
        "bend losses or tissue motion. Estimates are unvalidated. Volume does not measure RV outflow room.",
        10,
    )
    page.text(
        16,
        259,
        "All ranks describe the selected model and filters. Check the MRI flags and unverified end fits.",
        10,
    )
    page.text(
        16,
        267,
        "HVSMR-2.0, Pace et al. (2024), CC BY 4.0. Derived geometry. Training cases only.",
        9,
        GRAY,
    )
    return page


def normalizeAll(x, ids):
    return (x - x[ids].min()) / max(1e-15, np.ptp(x[ids]))


def meshFile(path, pts, tri):
    p = vtk.vtkPoints()
    p.SetData(numpy_to_vtk(np.ascontiguousarray(pts, dtype="f"), deep=True))
    t = vtk.vtkCellArray()
    t.SetData(
        3,
        numpy_to_vtkIdTypeArray(
            np.ascontiguousarray(tri, dtype=np.int64).ravel(), deep=True
        ),
    )
    mesh = vtk.vtkPolyData()
    mesh.SetPoints(p)
    mesh.SetPolys(t)
    writer = vtk.vtkSTLWriter()
    writer.SetFileName(str(path))
    writer.SetInputData(mesh)
    writer.SetFileTypeToBinary()
    if writer.Write() != 1 or not path.exists():
        raise IOError("STL write failed")


def export(parent, m, search, ranks):
    g = m.g
    folder = Path(parent)
    name = "Study-%s-%s-A%03d-B%03d" % (g.key, g.source, g.a + 1, g.b + 1)
    tmp = Path(tempfile.mkdtemp(prefix=".review-", dir=folder))
    try:
        writePDF(tmp / "Comparison.pdf", [comparison(m, ranks)])
        writePDF(
            tmp / "Paper-patches.pdf",
            [patternPage(g, g.a, "A"), patternPage(g, g.b, "B")],
        )
        with (tmp / "Candidates.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "study",
                    "anchor",
                    "design",
                    "rank",
                    "eligible",
                    "frontier",
                    "weighted_score",
                    "flow_ml_s",
                    "loss_mmhg",
                    "peak_mean_m_s",
                    "volume_ml",
                    "min_area_mm2",
                    "patch_mm2",
                    "outside_rv",
                    "samples",
                    "near_other_label",
                    "flagged_steps",
                    "max_mid_gap_mm",
                    "in_offset_mm",
                    "out_offset_mm",
                ]
            )
            for j in g.unique:
                w.writerow(
                    [
                        g.key,
                        g.source,
                        j + 1,
                        m.place.get(j, ""),
                        int(j in m.eligible),
                        int(m.front[j]),
                        m.score[j] if np.isfinite(m.score[j]) else "",
                        m.rate,
                        m.loss[j],
                        m.peak[j],
                        m.ml[j],
                        g.lumenArea[j].min(),
                        g.area[j],
                        g.bad[j],
                        g.count,
                        g.ambiguous[j].sum(),
                        g.jumpCount[j],
                        g.midError[j].max(),
                        *g.offset[j],
                    ]
                )
        with (tmp / "Sections.csv").open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(
                [
                    "slot",
                    "design",
                    "section",
                    "distance_mm",
                    "area_mm2",
                    "conductance_mm4",
                    "mean_m_s",
                    "viscous_mmhg",
                ]
            )
            for slot, j in zip("AB", [g.a, g.b]):
                for i in range(len(g.t)):
                    w.writerow(
                        [
                            slot,
                            j + 1,
                            i + 1,
                            m.distance[j, i],
                            g.lumenArea[j, i],
                            m.K[j, i],
                            m.speed[j, i],
                            m.pressure[j, i],
                        ]
                    )
                prefix = "%s-%03d-" % (slot, j + 1)
                meshFile(tmp / (prefix + "patch.stl"), g.skin[j].reshape(-1, 3), g.tri)
                meshFile(
                    tmp / (prefix + "passage.stl"),
                    search.boundary.vertices(g, j),
                    g.faces,
                )
        meta = dict(
            stage=5,
            study=g.key,
            source=g.source,
            A=int(g.a) + 1,
            B=int(g.b) + 1,
            rate_ml_s=m.rate,
            loss_weight_percent=m.weight,
            rank_by=ranks[m.mode],
            zero_flags=m.strict,
            frontier_only=m.frontOnly,
            viscosity_Pa_s=0.0035,
            pressure_reference="outlet zero",
            model="Steady section-wise viscous approximation. No 3D CFD or patient validation.",
            geometry="RAS mm, open patch and two-port passage. Estimated RV blood-pool boundary. Research only.",
            attribution="Pace et al. HVSMR-2.0 (2024) https://doi.org/10.6084/m9.figshare.c.7074755.v2 CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
        )
        (tmp / "Settings.json").write_text(json.dumps(meta, indent=2))
        # Reserve a fresh directory even if the same selection was exported twice.
        dest = Path(tempfile.mkdtemp(prefix=name + "-", dir=folder))
        try:
            for f in tmp.iterdir():
                os.rename(f, dest / f.name)
        except Exception:
            shutil.rmtree(dest, ignore_errors=True)
            raise
        return dest
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
