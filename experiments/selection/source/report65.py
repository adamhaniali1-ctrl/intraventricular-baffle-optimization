from pathlib import Path
import json
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as F
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

P = Path(".")
for name, tag in [("R", "400Regular"), ("B", "700Bold")]:
    F.registerFont(TTFont(name, "base/IBMPlexSans_" + tag + ".ttf"))
W, H = 612, 792
c = Canvas("Baffle-Stage-6.5.pdf", pagesize=(W, H))
c.setTitle("Stage 6.5 | Shared sheet geometry")
c.setAuthor("Baffle Planner • Research review")
navy = "#142E43"
ink = "#1D3647"
mut = "#476070"
sea = "#006E67"
line = "#CBD8DF"
red = "#A83A1E"
pale = "#E8F4F1"
blue = "#285F9B"


def txt(x, y, s, sz=11, f="R", co=ink, right=False):
    c.setFillColor(HexColor(co))
    c.setFont(f, sz)
    (c.drawRightString if right else c.drawString)(x, H - y, s)


def rect(x, y, w, h, col):
    c.setFillColor(HexColor(col))
    c.rect(x, H - y - h, w, h, fill=1, stroke=0)


def stroke(x, y, x1, y1, col=line, w=0.7):
    c.setStrokeColor(HexColor(col))
    c.setLineWidth(w)
    c.line(x, H - y, x1, H - y1)


def para(y, s, sz=11.5, x=44, w=524, co=ink, lead=None, f="R"):
    lead = lead or sz * 1.37
    for l in simpleSplit(s, f, sz, w):
        txt(x, y, l, sz, f, co)
        y += lead
    return y


def top(n, tag, title, intro):
    global pn
    pn = n
    txt(44, 36, "BAFFLE PLANNER     /     ALGORITHM 02", 9, "B", sea)
    txt(568, 36, tag.upper(), 9, "B", mut, True)
    stroke(44, 49, 568, 49, navy, 1)
    assert F.stringWidth(title, "B", 25) < 525, title
    txt(44, 86, title, 25, "B", navy)
    y = para(111, intro, 12.2, co=mut, lead=16.5)
    stroke(44, 749, 568, 749)
    txt(
        44,
        768,
        "27 DEC 2026     /     RESEARCH ONLY     /     NO CLINICAL VALIDATION",
        8.5,
        "B",
        mut,
    )
    txt(568, 768, "%02d   /   03" % n, 9, "B", navy, True)
    return y + 10


def end(y):
    print(pn, y)
    if y > 747:
        print("OVERFLOW")
    c.showPage()


def sub(y, h, s, sz=11.4):
    txt(44, y, h, 14, "B", navy)
    return para(y + 19, s, sz, lead=14.8) + 12


def note(y, title, s):
    lines = simpleSplit(s, "R", 11.2, 493)
    rect(44, y, 524, 41 + 15 * len(lines), pale)
    rect(44, y, 3, 41 + 15 * len(lines), sea)
    txt(58, y + 19, title, 11.4, "B", sea)
    return para(y + 36, s, 11.2, 58, 493, ink, 15) + 12


def table(y, headers, rows, pos):
    rect(44, y, 524, 22, navy)
    for i, h in enumerate(headers):
        txt(pos[i], y + 15, h, 9.8, "B", "#FFFFFF", i > 0)
    y += 22
    for j, r in enumerate(rows):
        if j % 2 == 0:
            rect(44, y, 524, 23, "#EDF3F5")
        for i, h in enumerate(r):
            txt(pos[i], y + 15, str(h), 10.8, "B" if i == 0 else "R", ink, i > 0)
        y += 23
    return y + 19


from summary65 import rows, np

d = rows("decisions65")
y = top(
    1,
    "Stage 6.5   /   Decision",
    "One sheet across changing walls",
    "Three of four local chambers now have a redesigned patch that passes the geometry screens. The fourth has an inlet conflict. We withhold pressure rankings for all four.",
)
y = (
    note(
        y,
        "What changed",
        "The generator chooses a seam that is less sensitive to roughness. It then finds a single flat outline that can take several 3D shapes as the supporting wall changes. The original distortion thresholds stayed fixed.",
    )
    + 20
)
txt(
    44, y, "Study 025    /    Cross-section through the redesigned sheet", 14, "B", navy
)
a = np.load("fits/025-8.npz")
for X, b, lab in [(58, 0, "Smoothed wall"), (331, 1, "Original wall samples")]:
    shape = a["shape" + str(b)]
    ix = np.flatnonzero(shape[:, 0] == 7)
    ix = ix[np.argsort(shape[ix, 1])]
    base = a["shape0"][ix, 2] - a["z"][ix] + b * a["delta"][ix]

    def lineplot(p, col):
        q = np.c_[X + (shape[ix, 1] - 4.5) * 24, y + 127 - (p + 2) * 17]
        for left, right in zip(q, q[1:]):
            stroke(*left, *right, col, 2)

    rect(X - 12, y + 14, 249, 141, "#F0F4F6")
    txt(X, y + 33, lab, 11, "B", navy)
    lineplot(base, blue)
    lineplot(shape[ix, 2], "#AD6210")
y = (
    para(
        y + 173,
        "Gold traces the patch and blue traces the support. The seam follows the wall at both edges. A shared pattern allows the interior to span small bumps. Axes are in benchmark units.",
        10.5,
        co=mut,
    )
    + 10
)
y = table(
    y,
    ["Study", "New shapes", "Rim + sheet", "Peak ratio", "Decision"],
    [
        [
            r["key"],
            r["unique"],
            r["shortlist"],
            "%.4f" % float(r["peak_K"]),
            "Review inlet" if r["key"] == "034" else "Geometry pass",
        ]
        for r in d
    ],
    [54, 204, 313, 417, 554],
)
y = (
    para(
        y,
        "Shape counts use the coarse screen. Peak ratios refer to one selected example per study, taking the maximum over two mesh resolutions and 11 wall versions. The ratio limit is 1.0800.",
        10.4,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "Read the counts carefully",
    "The 57 earlier designs yielded 54 distinct height profiles once we replaced their original seams. After one height retry sequence, 54 redesigned sheets met the flat-pattern limits. Forty-two also passed the inlet and area screens. Only three representatives received the full flow checks. These are development results on four local surfaces.",
)
end(y)
y = top(
    2,
    "Geometry   /   Method",
    "How the revised fit works",
    "The original test applied the wall’s displacement to every part of the patch. It also locked each interior material point to one mesh vertex. In Stage 6.5 we kept that test as a comparison.",
)
y = sub(
    y,
    "01    Check for an impossible inlet before ranking",
    "Apply one transform per study to 23 saved VSD-RimNet contours. Test the distance to the chamber edge minus the absolute depth offset. In study 034 the −R and −A window tests require space outside the chamber. The worst deficit is 0.385 fixture units. No seam inside this box can satisfy that allowance. This is a limit of the test setup and estimates.",
)
y = sub(
    y,
    "02    Route the seam and adapt the roof",
    "Penalize stretches of the wall where smoothing changes slope along the seam. Compare a wider family when the central passage gets too small. Anchor the perimeter on each wall, extend the displacement smoothly through the interior and lift the roof locally to maintain clearance. The support stays fixed for every candidate on a given wall.",
)
y = sub(
    y,
    "03    Fit one flat perimeter to six wall shapes",
    "Jointly solve the material coordinates with identical edge points, allowing interior points to move within the sheet. Check five intermediate wall fractions by interpolation. At each resolution we fit a separate common outline. We check for triangle flips, crossing edges, maximum direction ratio 1.08, scale distortion 0.35 and seam mismatch 25%.",
)
y = table(
    y,
    ["Example", "Peak extension", "Peak shortening", "Seam mismatch"],
    [
        [
            a["key"],
            "%.1f%%" % (100 * float(a["peak_extension"])),
            "%.1f%%" % (100 * float(a["peak_shortening"])),
            "%.1f%%" % (100 * float(a["peak_edge"])),
        ]
        for a in d
    ],
    [54, 236, 401, 552],
)
y = (
    para(
        y,
        "Length changes use the fine sheet. Seam mismatch takes the worse mesh. Values for 034 describe a diagnostic sheet that failed the inlet check.",
        10.3,
        co=mut,
    )
    + 12
)
y = note(
    y,
    "Physical performance remains unknown",
    "Forcing the sheet to follow every wall bump with fixed interior correspondence still failed all four examples. Our new assumptions make a geometric fit possible. A physical sheet could wrinkle, stretch differently or load the seam unevenly. No material test has been performed.",
)
end(y)
y = top(
    3,
    "Numerics   /   Limits",
    "Why the pressure ranking stays open",
    "We simulated the two endpoint walls with fixed imposed flow. Each of three redesigned examples had 23 inlet outlines on two tunnel grids, plus two grids for the remaining pathway. That makes 288 runs, followed by 12 additional refinement runs.",
)
y = table(
    y,
    ["Study", "Tunnel at ports", "Inside tunnel", "Route B max", "B ceiling"],
    [
        [
            a["key"],
            ("%.2f / %.2f" % (float(a["A4"]), float(a["A6"]))),
            ("%.2f / %.2f" % (float(q["inside4"]), float(q["inside6"]))),
            "%.4f" % max(float(a["B3"]), float(a["B4"])),
            "%.4f" % float(a["cap"]),
        ]
        for a, q in zip([t for t in d if t["solves"] != "0"], rows("numerics65"))
    ],
    [54, 224, 353, 466, 554],
)
y = (
    para(
        y,
        "Each tunnel pair shows the worst dimensionless pressure drop at 4 then 6 cells per unit. B uses 3 and 4 cells per unit. Its ceiling comes from the earlier baseline. These results have no clinical pressure units.",
        10.6,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "Pressure depends on the sampling location",
    "Across 138 matched comparisons the largest change from 4 to 6 cells per unit was 20.9% at the forced ports and 1.9% at the interior probes. We rechecked the primary and worst 6-cell scenarios for each wall. The largest change from 6 to 8 cells per unit was 16.5% at the ports and 2.4% inside. Interior probes measure a different quantity and exclude some entrance and exit effects.",
)
y = sub(
    y,
    "How the software handles disagreement",
    "For the previous study 000 comparison, C034 had a lower worst drop on the coarse grid and B3 led on the finer one. The software flags their overlapping numerical ranges as unresolved. A successful solver check alone gives no evidence that one design is superior.",
)
y = sub(
    y,
    "Development choices that limit the conclusion",
    "The seam search, outlet taper and height choices were adjusted on these examples. Each case uses an MRI-derived local surface and artificial openings with rescaled contour estimates from earlier training studies. The wall variants share the same underlying samples. No independent labels, calibrated error rates or material properties were available.",
)
y = para(
    y,
    "Source    /    Modified HVSMR-2.0 right-ventricular surfaces, Pace et al. (2024). The original planner remains unchanged. This release includes a standalone research viewer.",
    10.5,
    co=mut,
)
for url in [
    "https://doi.org/10.6084/m9.figshare.c.7074755.v2",
    "https://creativecommons.org/licenses/by/4.0/",
]:
    txt(44, y, url, 10, "R", blue)
    c.linkURL(
        url, (44, H - y - 3, 44 + F.stringWidth(url, "R", 10), H - y + 10), relative=0
    )
    y += 15
end(y)
c.save()
