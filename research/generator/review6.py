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
c = Canvas("Baffle-Stage-6.pdf", pagesize=(W, H))
c.setTitle("Stage 6 | Fixed patch uncertainty")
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


from rim6 import *


def load(n):
    return list(csv.DictReader(open(n + ".csv")))


rows = load("ranked")
y = top(
    1,
    "Stage 6    /    Findings",
    "When the opening moves",
    "We tested the same patch against 23 VSD outlines per study. A separate wall test then checked how much the design depended on smoothing. No shortlisted design passed both tests.",
)
y = (
    note(
        y,
        "Decision   /   Withhold the final ranking on all four studies",
        "Three studies passed the rim tests. One failed even before the wall test. These tests flag designs for review. They cannot predict the outcome of a repair.",
    )
    + 22
)
txt(44, y, "Study 034    /    Fixed patch C024", 14, "B", navy)
q = mapped("034")
s = plans("034")["C024"]


def outline(a, color, width):
    for p, r in zip(a, np.roll(a, -1, axis=0)):
        stroke(*p[:2], *r[:2], color, width)


for cx, ix, lab in [(168, 0, "Primary estimate"), (436, 18, "Shifted window +A")]:
    Y = y + 93
    l, r, _ = extents(s, np.arange(15))

    def xy(x, y):
        return np.stack([cx + (x - 4) * 20, Y + (7 - y) * 16], axis=-1)

    def iso(x, y):
        return np.stack([cx + (x - 4) * 16, Y + (7 - y) * 16], axis=-1)

    rect(cx - 108, Y - 73, 216, 146, "#EAF0F3")
    a = np.r_[iso(np.arange(11), l[:11]), iso(np.arange(11)[::-1], r[:11][::-1])]
    for i in range(len(a)):
        if i != 10:
            stroke(*a[i], *a[(i + 1) % len(a)], navy, 1.5)
    x, w, _ = q[ix].T
    if ix:
        c.setDash(2, 2)
        outline(iso(*q[0].T[:2]), mut, 0.9)
        c.setDash()
    outline(iso(x, w), red if ix else sea, 2.0)
    txt(cx - 97, Y + 91, lab, 11, "B", red if ix else sea)
y = (
    para(
        y + 208,
        "Inlet detail in benchmark coordinates. The dark line traces the fixed seam near the inlet. The red outline crosses its lower edge. The primary estimate is dashed for comparison.",
        10.6,
        co=mut,
    )
    + 15
)
y = table(
    y,
    ["Study", "Screened", "All 23 rims", "Flow shortlist", "All checks"],
    [
        [a["key"], a["screened"], a["all_outlines"], a["simulated"], "0"]
        for a in load("summary")
    ]
    + [["Total", "784", "592", "57", "0"]],
    [54, 208, 315, 448, 552],
)
y = sub(
    y,
    "Why 034 matters",
    "Stage 5.6 found an attractive pressure trade-off for C024 in an artificial chamber. One shifted outline now crosses the seam and two fail the extra depth check. All 192 eligible designs on that surface share those failures. Changing pressure priorities cannot fix that mismatch.",
)
end(y)
y = top(
    2,
    "Stage 6    /    Experimental design",
    "One patch, 23 outlines",
    "The saved VSD-RimNet estimates are from the earlier baseline on four training studies. We did not retrain the model. There is no independent expert outline here to measure its true error.",
)
y = sub(
    y,
    "01    Preserve changes in location, shape and tilt",
    "Start with a 64-point rim, 16 conditional shape alternatives and six estimates from shifted search windows. Record the 3D centroid shift and tilt in the MRI frame. Each study uses one transform to map its primary rim onto the local test chamber at area 9. All other contours inherit that transform. Their actual location on the MRI-derived surface is unknown.",
)
y = sub(
    y,
    "02    Test the entire projected boundary",
    "Check side and end clearances at every contour vertex and every crossing of a patch station. For the depth check, subtract absolute distance from the primary plane from this projected margin. This one-for-one allowance is an experimental choice. A failed outline stops its simulation. No probability is attached to the 23 scenarios.",
)
y = sub(
    y,
    "03    Search again without hiding the failures",
    "Screen 784 eligible candidates from all three generators. At two remaining-space thresholds, minimize the worst estimated resistance across the outlines. This adds three distinct alternatives to 54 earlier designs. All three reach the two-pressure frontier in this development set. The search cannot change the common inlet constraints.",
)
y = sub(
    y,
    "04    Run separate pressure checks",
    "Of 1,311 design–outline pairs, 1,272 passed geometry checks and ran steady D3Q19 simulations. We withheld 13 for a boundary crossing and 26 for the depth allowance. The A score is the pressure drop between forced port cells at equal imposed flow. B uses the existing pressure result because its geometry stays fixed. These are dimensionless model outputs.",
)
y = sub(
    y,
    "05    Compare worst cases under the previous B limit",
    "Keep designs with 23 successful tests. Minimize the worst A drop subject to the best previous baseline B drop. Study 025 retained C103 and 035 retained C092. In 000 the worst A drop favored C034 over B3 by 0.15% at four cells per unit. At six cells per unit B3 led by 0.54%. Treat that ranking as unresolved.",
)
y = note(
    y,
    "Two limits on interpretation",
    "This pressure endpoint differs from the probes used in Stage 5.6. Do not compare absolute scores across stages. The contour transfer tests sensitivity in a normalized chamber, without reconstructing a patient-specific repair.",
)
end(y)
y = top(
    3,
    "Stage 6    /    Wall sensitivity",
    "Why the wall test stopped the ranking",
    "The four original support surfaces were smoothed during preprocessing. We used the corresponding unsmoothed height samples to test how much that choice matters.",
)
y = sub(
    y,
    "First, keep the 3D patch completely fixed",
    "Replace only the wall heights. Peak vertical mismatch at the seam ranged from about 0.077 to 0.216 mm across all 784 designs. The different wall versions no longer touch the patch exactly along its edge. Small numerical discrepancies are enough to fail an exact contact test.",
)
y = sub(
    y,
    "Then, allow movement but keep the flat pattern fixed",
    "Carry each patch vertically with the wall at fixed horizontal coordinates. Keep the original flat pattern, scale and seam correspondences. Compare the same pattern with five intermediate or full changes in wall height. This is a prescribed movement test. It cannot model how material would actually bend or stretch.",
)
txt(44, y, "Patterns passing the distortion limits", 14, "B", navy)
y = (
    para(
        y + 19,
        "Each column gives the fraction of the height difference added back to the smoothed wall. Counts include all 57 shortlisted designs, before any rim exclusions.",
        10.7,
        co=mut,
    )
    + 3
)
out = []
for k in studies + ["Total"]:
    g = [r for r in rows if r["key"] == k or k == "Total"]
    out.append(
        [k, len(g)]
        + [sum(r["pass_" + str(d)] == "True" for r in g) for d in (10, 25, 50, 75, 100)]
    )
y = table(
    y,
    ["Study", "Smooth", "10%", "25%", "50%", "75%", "100%"],
    out,
    [54, 193, 261, 332, 404, 480, 556],
)
y = sub(
    y,
    "Interpretation and next experiment",
    "The peak directional stretch ratio limit of 1.08 is especially sensitive to local roughness. The other limits were 0.35 for scale distortion and 0.25 for seam mismatch. These thresholds are experimental. Compare independently segmented walls, mesh resolutions and measured material response before using this screen to discard a design.",
)
y = para(
    y,
    "Source    /    Pace et al., HVSMR-2.0 (2024). Modified right-ventricular surfaces, artificial ports and saved VSD-RimNet predictions. No expert defect contours or clinical outcomes.",
    10.4,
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
