from pathlib import Path
import json
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as F
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

P = Path(".")
for name, tag in [("R", "400Regular"), ("B", "700Bold")]:
    F.registerFont(TTFont(name, "s4/source/base/IBMPlexSans_" + tag + ".ttf"))
W, H = 612, 792
c = Canvas("Baffle-ML-Stage-5.pdf", pagesize=(W, H))
c.setTitle("Algorithm 3   /   Stage 5   /   Sequential selection")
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
    txt(44, 36, "BAFFLE PLANNER     /     ALGORITHM 03     /     STAGE 5", 9, "B", sea)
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


from sweep5 import read, load, run
from policy import estimate
import numpy as np


def stats(g, m, s):
    return next(
        r
        for r in read(g + "_results.csv") + read(g + "_dual_results.csv")
        if r["mode"] == m and r["method"] == s and r["scale"] == "1.0"
    )


def row(g, label, m, s):
    r = stats(g, m, s)
    return [
        label,
        f"{100*float(r['exact']):.1f}%",
        f"{float(r['avg']):.2f}%",
        f"{float(r['worst']):.1f}%",
    ]


y = top(
    1,
    "Selection experiment",
    "Choose the next patch after each result",
    "Each chamber has 34 candidates. The planner can test four. Success means finding the lowest tunnel pressure drop (A) among the designs that satisfy a chosen pulmonary pressure limit (B).",
)
y = (
    note(
        y,
        "Keep the sequential rule for the next prototype",
        "On the second additional set, the four picks included the best qualifying patch across 88.1% of the tested range. With identical predictions but the last three choices locked in advance, the figure was 79.5%. The sequential rule also produced a larger worst miss.",
    )
    + 20
)
txt(44, y, "Second additional set    /    same four-design budget", 14, "B", navy)
q = [
    row("freshB", a, b, s)
    for a, b, s in [
        ("Stage 4 original", "stage3", "static"),
        ("Stage 4 reference", "centered", "static"),
        ("Updated scores, fixed picks", "net75", "static"),
        ("Updated scores, one at a time", "net75", "greedy"),
    ]
]
q.append(["Geometry only, one at a time", "83.2%", "1.18%", "29.9%"])
y = table(
    y + 10,
    ["Rule", "Best found", "Mean extra A", "Worst extra A"],
    q,
    [54, 327, 437, 554],
)
y = (
    para(
        y,
        "All five rules found at least one qualifying design whenever one existed in this comparison. Extra A is the percentage above the best qualifying A among all 34 candidates. The simpler geometry rule had a smaller mean and worst penalty. There is no single winner on every measure.",
        10.5,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "What changed",
    "We kept both neural models frozen. The selected rule uses the reference-trained network for A. For B it combines the network with a quick estimate of resistance across the entire passage. After each simulation it updates the predictions for similar candidates and recalculates which patch to test next.",
)
y = sub(
    y,
    "How the data were separated",
    "The original 102 designs and 102 additional designs in set A informed selection. We chose the rule before reviewing the results of set B, another 102 designs. Each set reuses the same three development chambers. Some shapes are close to previous ones. This tests different patches within known anatomies.",
)
y = para(
    y,
    "We ran 408 new single-route simulations for the two additional sets to create comparison data. The selector can request four paired results per decision. These study results use simplified, steady-flow chambers and dimensionless pressures.",
    10.6,
    co=mut,
)
end(y)
y = top(
    2,
    "Worked replay    /    Set B, chamber 000",
    "How the third choice changed",
    "At 110% of the benchmark limit, the pulmonary drop must be at most 0.30647. At first, design 9/C025 appeared slightly over the limit. A second result changed the estimate.",
)
c0, ans, base = load("freshB", "000", "net75")
idx, obs, mu, w = run(c0, base * 1.1, lambda j: ans[j], "greedy")
data = [
    [
        f"{i+1}    {c0.ids[j]}",
        "Reference" if mu[i] is None else f"{mu[i][1]:.5f}",
        f"{ans[j,1]:.5f}",
        f"{ans[j,0]:.3f}",
    ]
    for i, j in enumerate(idx)
]
y = table(
    y,
    ["Simulation", "Predicted B", "Measured B¹", "Measured A¹"],
    data,
    [54, 303, 430, 555],
)
y = (
    para(
        y,
        "¹ Measured inside the simulator. All four designs passed this B limit.",
        10.2,
        co=mut,
    )
    + 15
)
txt(44, y, "Estimated and simulated B for 9/C025", 13.5, "B", navy)
X = lambda z: 213 + 310 * (z - 0.303) / 0.009
v = base * 1.1
rect(213, y + 30, X(v) - 213, 104, pale)
for j, (title, z) in enumerate(
    [
        ("After the first result", 0.31008694),
        ("After the second result", 0.30569108),
        ("Actual third simulation", 0.30497183),
    ]
):
    yt = y + 52 + 33 * j
    txt(44, yt, title, 10.8, "R", ink)
    stroke(213, yt - 4, 523, yt - 4, line)
    c.setFillColor(HexColor(sea if z <= v else red))
    c.circle(X(z), H - yt + 4, 4, fill=1, stroke=0)
    txt(X(z) + 8, yt - 5, f"{z:.5f}", 9.8, "B", sea if z <= v else red)
stroke(X(v), y + 22, X(v), y + 137, navy, 1.1)
txt(X(v) + 5, y + 27, "Limit", 9, "B", navy)
y += 161
y = sub(
    y,
    "What led to the change?",
    "The measured B of the second design was lower than predicted. The selector gave more weight to that error for designs with similar geometry scores and predicted pressures. Design 9/C025 moved just below the limit. It had a promising A, so it became the third choice.",
)
y = sub(
    y,
    "Why this helped here",
    "The original fixed list with the same starting predictions missed 9/C025. Its best qualifying choice had 35.6% more tunnel pressure drop. The sequential list contained the best option in this comparison.",
)
y = note(
    y,
    "A case where it hurt",
    "In set B, chamber 035 at 115% of the limit, the sequential rule missed 18/U005. The chosen design had 48.9% extra A. Open “A costly miss” in the accompanying offline replay to examine the choices.",
)
end(y)
y = top(
    3,
    "Budget and limitations",
    "Where the four simulations go",
    "The first patch leaves the most room for the pulmonary route. Each subsequent choice minimizes predicted A among predicted qualifiers. If none remain, it tries the lowest estimated B. Only simulated results can enter the final recommendation.",
)
txt(
    44,
    y + 5,
    "Range where the best design has been found    /    Set B",
    13.4,
    "B",
    navy,
)
r = read("freshB_dual_curves.csv")
for n in range(1, 5):
    z = np.mean(
        [
            float(q["exact"])
            for q in r
            if q["mode"] == "net75"
            and q["method"] == "greedy"
            and int(q["budget"]) == n
        ]
    )
    t = y + 35 + 29 * (n - 1)
    txt(44, t, f"{n} design" + ("s" if n > 1 else ""), 11, "R", navy)
    rect(130, t - 11, 382, 13, "#E4EBEF")
    rect(130, t - 11, 382 * z, 13, sea)
    txt(559, t, f"{z*100:.1f}%", 11, "B", navy, True)
y += 154
q = []
for label, g in [
    ("Original", "original"),
    ("Additional A", "new"),
    ("Additional B", "freshB"),
]:
    a = stats(g, "net75", "static")
    b = stats(g, "net75", "greedy")
    q.append(
        [label]
        + [f"{100*float(v['exact']):.1f}%" for v in [a, b]]
        + [f"{float(v['avg']):.2f}%" for v in [a, b]]
    )
y = table(
    y,
    ["Set", "Fixed best", "Sequential best", "Fixed extra A", "Sequential extra A"],
    q,
    [54, 225, 340, 440, 559],
)
y = sub(
    y,
    "How we scored the range",
    "The B limit varies from 95% to 120% of its earlier benchmark value. We evaluated each interval where the decisions and qualifying designs stay the same. We weighted by interval length, excluded intervals without a qualifying design and averaged the three chambers equally. This is a sensitivity analysis, not a probability of clinical success.",
)
y = sub(
    y,
    "How the update works",
    "B uses a 75% neural and 25% grid estimate on a log scale. These weights were explored during development. At each step, we compute the gap between each predicted and simulated log drop and transfer a weighted average of those errors to the remaining designs. Model weights stay fixed.",
)
y = sub(
    y,
    "Next test",
    "Check the size of rare misses and whether a design just over the predicted limit deserves a simulation. Compare against the geometry-only selector on new chambers. Test uncertain walls separately. The current results do not establish clinical performance or an end-to-end speedup.",
)
y = para(
    y,
    "Derived from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2 under CC BY 4.0. The archive contains the frozen weights, decision paths, simulator, checks and replay.",
    9.5,
    co=mut,
)
end(y)
c.save()
