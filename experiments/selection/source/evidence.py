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
c = Canvas("Baffle-Design-Diversity.pdf", pagesize=(W, H))
c.setTitle("Algorithm 2 | Design diversity and simulation budget")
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
    txt(568, 768, "%02d   /   04" % n, 9, "B", navy, True)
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


def view(k, group="pooled"):
    return next(r for r in rows("counts") if r["key"] == k and r["group"] == group)


def label(a):
    return f"{int(a):,}"


d = rows("summary")
cases = [a["key"] for a in d]
y = top(
    1,
    "Decision   /   Algorithm 3",
    "Is a second ML model justified?",
    "The present evidence favors a cheap geometry screen followed by direct simulation of a shortlist. A learned predictor would have to beat that workflow at the same simulation budget.",
)
y = (
    note(
        y,
        "What the earlier count of 14 meant",
        "Each study contributed 14 designs to a development shortlist. That count reflected earlier choices about the seam and the height profiles we carried forward. It was never a limit on the number of patches the generator could produce.",
    )
    + 21
)
txt(44, y, "How many designs survive each screen?", 14, "B", navy)
y = table(
    y + 11,
    ["Study", "Basic checks", "Pattern tests", "Passed", "10% apart¹"],
    [
        [
            a["key"],
            label(a["pool"]),
            a["screened"],
            a["observed_pass"],
            a["confirmed10"] + "–" + a["upper10"],
        ]
        for a in d
    ]
    + [["034", "Inlet failed", "—", "—", "—"]],
    [54, 222, 354, 430, 556],
)
y = (
    para(
        y,
        "¹ The low end is a set we found among checked designs. The high end is an upper bound even if every untested candidate passes. These are not confidence intervals. All counts are per local test chamber.",
        10.5,
        co=mut,
    )
    + 15
)
y = sub(
    y,
    "What counts as a different design?",
    "Compare the space occupied by two tunnels on the same wall. A difference of 10% means at least one tenth of their combined footprint in 3D belongs to just one tunnel. This is an engineering comparison. No evidence establishes a clinically important cutoff.",
)
y = sub(
    y,
    "What actually matters for choice?",
    "We simulated 34 alternatives per study with a common inlet and wall. Some wide tunnels had lower losses on route A but higher losses on route B. A tight ceiling on B sharply reduced the number of options. The earlier 034 inlet failure remains unresolved.",
)
y = sub(
    y,
    "Decision rule for the next model",
    "First measure end-to-end time and pressure errors on new anatomy with an independent solver. Then ask whether a learned ranking can recover better trade-offs under the same budget. If most of the remaining cost is verifying uncertainty, predicting the failure of a design across multiple anatomies may be more useful than predicting one nominal pressure.",
)
end(y)
y = top(
    2,
    "Diversity   /   Search limits",
    "Thousands of shapes, many near copies",
    "We used only previously eligible height profiles and the existing 24 seam options. We paired them exhaustively within each study. The approved wall, exclusion zone and shape limits stayed fixed.",
)
y = table(
    y,
    ["Study", "Profiles", "Pairs tried", "Fixed seam¹", "All seams²"],
    [
        [
            a["key"],
            a["profiles"],
            label(a["attempted"]),
            a["fixed_pass"],
            label(a["pool"]),
        ]
        for a in d
    ],
    [54, 179, 304, 431, 553],
)
y = (
    para(
        y,
        "¹ Confirmed coarse pattern passes using the single Stage 6.5 seam, with its default amplitude. ² Unique nominal meshes after inlet, clearance and area checks, before checking flat patterns.",
        10.4,
        co=mut,
    )
    + 16
)
txt(44, y, "How the spacing threshold changes the answer", 14, "B", navy)
y = table(
    y + 10,
    ["Study", "5% apart", "10% apart", "15% apart", "20% apart"],
    [
        [a["key"]]
        + [a["confirmed" + q] + "–" + a["upper" + q] for q in ["5", "10", "15", "20"]]
        for a in d
    ],
    [54, 198, 316, 434, 553],
)
y = sub(
    y,
    "How to read the bounds",
    "We approximated tunnel overlap on the nominal mesh using volume-weighted vertex heights. The lower bound uses verified, mutually separated examples. The upper bound puts shapes into groups where every pair is closer than the threshold. Any separated set can contain at most one member per group. These bounds apply to the tested design family only.",
)
txt(44, y, "Estimated flat-pattern passes before removing near copies", 13.4, "B", navy)
y = table(
    y + 11,
    ["Study", "Uniform sample", "Estimate", "95% interval"],
    [
        [
            a["key"],
            a["random_pass"] + " / 96",
            label(a["projection"]),
            label(a["lo"]) + "–" + label(a["hi"]),
        ]
        for a in d
    ],
    [54, 248, 392, 554],
)
y = para(
    y,
    "Each uniform sample was drawn without replacement. We inverted the hypergeometric distribution for a finite-pool interval. We also tested widely spaced designs and every basic survivor on the fixed seam. Only the random sample contributes to the estimate. No interval describes a new patient.",
    10.6,
    co=mut,
)
end(y)
y = top(
    3,
    "Flow   /   Trade-offs",
    "Which options are worth comparing?",
    "Each point represents one design. Lower pressure drop is preferred on each axis. The colored points are the choices for which no other measured design improves one drop without worsening the other.",
)
for q, k in enumerate(cases):
    a = [r for r in rows("designs") if r["key"] == k and r["A4w0"] and r["B3w0"]]
    x = 56 + 177 * q
    w = 148
    v = np.array([[float(i["A4w0"]), float(i["B3w0"])] for i in a])
    lo = v.min(0)
    hi = v.max(0)
    X = lambda z: x + (z - lo[0]) / (hi[0] - lo[0]) * w
    Y = lambda z: y + 170 - (z - lo[1]) / (hi[1] - lo[1]) * 116
    txt(x, y + 13, "Study " + k, 12, "B", navy)
    txt(x, y + 39, "B   %.2f" % hi[1], 9, "R", mut)
    stroke(x - 4, y + 48, x - 4, y + 176)
    stroke(x - 4, y + 176, x + w + 3, y + 176)
    c.setDash(2, 2)
    stroke(x - 4, Y(float(a[0]["cap"])), x + w + 3, Y(float(a[0]["cap"])), red, 0.9)
    c.setDash()
    for item, (A, B) in sorted(zip(a, v), key=lambda p: p[0]["front"]):
        c.setFillColor(HexColor(sea if item["front"] == "True" else "#A0B3C0"))
        c.setStrokeColor(HexColor("#FFFFFF"))
        c.setLineWidth(0.45)
        c.circle(X(A), H - Y(B), 3.2, stroke=1, fill=1)
    txt(x, y + 191, "%.1f" % lo[0], 9, "R", mut)
    txt(x + w, y + 191, "%.1f  A" % hi[0], 9, "R", mut, True)
y = (
    para(
        y + 214,
        "A is the tunnel drop measured inside the passage. B is the remaining pathway drop. The dashed line marks the historical B ceiling. Values are dimensionless. Each plot uses its own scale.",
        10.4,
        co=mut,
    )
    + 12
)
y = table(
    y,
    ["Study", "Simulated", "Trade-offs", "Spaced¹", "Within B limit"],
    [
        [k] + [view(k)[n] for n in ["n", "front", "separated_front", "under_cap"]]
        for k in cases
    ],
    [54, 182, 302, 407, 551],
)
y = (
    para(
        y,
        "¹ A greedy subset of the trade-offs differing by at least 10% on one pressure measure relative to the larger value. This is a sensitivity check, not a clinical threshold.",
        10.2,
        co=mut,
    )
    + 13
)
y = sub(
    y,
    "How much does the wall or grid change the selection?",
    "We reran the 42 original designs on the smoothed and unsmoothed walls at two grid sizes for each route. Only "
    + ", ".join(view(k, "two_walls")["under_cap"] for k in cases)
    + " designs respectively met the historical B ceiling on every run. The extra designs had nominal runs only. A single primary opening was used throughout.",
)
end(y)
y = top(
    4,
    "Simulation budget   /   Four choices",
    "Can geometry pick four good options?",
    "We replayed a four-design budget from the 34 measured designs in each chamber. Each choice requires two flow solves. We used the measured results only to score each selection.",
)
b = [a for a in rows("baseline") if a["budget"] == "4"]
pct = lambda v: f"{100*float(v):.1f}%"
y = table(
    y,
    ["Study", "Random mean", "Geometry", "Reserve one", "Best possible"],
    [
        [
            a["key"],
            pct(a["random_mean"]),
            pct(a["geometry"]),
            pct(t["coverage"]),
            pct(a["oracle"]),
        ]
        for a, t in zip(b, rows("reserve"))
    ],
    [54, 217, 322, 434, 555],
)
y = sub(
    y,
    "What the percentages measure",
    "We scaled the observed pressure drops on each axis from 0 to 1. Each choice covers the rectangle between its point and (1.1, 1.1). The score is the union of those rectangles divided by the area covered by all 34 designs. We checked all 46,376 sets of four for the random mean and the best possible score. Coverage measures breadth of options. It does not measure prediction accuracy.",
)
y = sub(
    y,
    "How we chose the four",
    "The first rule greedily added designs using two geometric estimates, resistance from the tunnel height and minimum remaining area for B. After seeing a miss on 000, we tried reserving the first slot for the most B space and applying the same rule to the other three. This follow-up used the same cases.",
)
y = table(
    y,
    ["Study", "Within limit / 34", "Geometry / 4", "Reserve / 4", "A penalty¹"],
    [
        [
            a["key"],
            a["strict"],
            a["four_strict"],
            t["hits"],
            "%.1f%%" % float(t["regret_pct"]),
        ]
        for a, t in zip(rows("ceiling"), rows("reserve"))
    ],
    [54, 215, 348, 457, 554],
)
y = (
    para(
        y,
        "¹ Extra drop on A for the best qualifying reserved choice relative to the best qualifying design among all 34. The ordinary rule found the best qualifying choice on 025 and 035 but missed every qualifying choice on 000.",
        10.3,
        co=mut,
    )
    + 6
)
y = (
    note(
        y,
        "Where a learned model could help",
        "Study 035 lost 25.6% on route A with the reserve rule despite high overall coverage. A useful model would find a qualifying design and reduce this penalty on unseen cases, using the same number of simulations.",
    )
    + 16
)
y = para(
    y,
    "Limits  /  Local MRI-derived wall tiles with artificial openings and rescaled training-case contour predictions. Three development cases, one inlet per flow test, steady rigid-wall simulations and selected subsets. No independent validation, calibrated pressure, patient-specific repair or surgical template.",
    10,
    co=mut,
)
y = para(
    y + 4,
    "Derived from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2  •  CC BY 4.0",
    9.3,
    co=mut,
)
end(y)
c.save()
