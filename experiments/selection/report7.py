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
c = Canvas("Baffle-ML-Stage-7.pdf", pagesize=(W, H))
c.setTitle("Algorithm 3   /   Stage 7   /   Architecture decision")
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
    txt(44, 36, "BAFFLE PLANNER     /     ALGORITHM 03     /     STAGE 7", 9, "B", sea)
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


from sweep5 import read


def summary(f):
    return {r["plan"]: r for r in read("summary" + f + ".csv") if r["limit"] == "1.6"}


a = summary("7")
b = summary("7b")


def row(d, name, label):
    r = d[name]
    return [
        label,
        "%.2f" % float(r["queries"]),
        "%.2f%%" % (100 * float(r["exact"])),
        "%.2f%%" % float(r["avg"]),
        "%.2f%%" % (100 * float(r["large"])),
        "%.1f%%" % float(r["worst"]),
    ]


def tbl(y, d, names):
    return table(
        y,
        ["Selection rule", "Tests", "Exact best", "Mean excess", "Over 10%", "Worst"],
        [row(d, n, l) for n, l in names],
        [54, 238, 322, 419, 493, 556],
    )


y = top(
    1,
    "Decision",
    "A fifth test when the rules disagree",
    "The recommended research model tests four designs. If a second, more exploratory rule proposes a different fourth choice, the selector tests that design too.",
)
y = (
    note(
        y,
        "What counts as the best baffle?",
        "Each test measures the simulated pressure drop in two passages. Among designs meeting the limit on the remaining passage (B), the selector keeps the one with the lowest drop through the baffle (A). A prediction alone cannot win.",
    )
    + 24
)
txt(
    44, y, "Confirmation set    /    10 new walls, 24 designs per wall", 13.8, "B", navy
)
y = tbl(
    y + 13,
    b,
    [
        ("both", "Test both on disagreement"),
        ("matched", "Ordinary fifth, same cost"),
        ("full", "Original four tests"),
        ("five", "Always five ordinary tests"),
        ("geometry_tuned", "Tuned geometry, four"),
        ("tuned5", "Tuned geometry, five"),
    ],
)
y = (
    para(
        y,
        "Exact best is the share of the tested limit range where the selector recovered the best of 24. Excess is the percentage by which the chosen A exceeded the best qualifying A. Over 10% measures how often this excess exceeded 10%. Each test uses two route solves.",
        10.3,
        co=mut,
    )
    + 13
)
y = sub(
    y,
    "The fifth choice earned its place",
    "With the same trigger and simulation cost, testing the borderline design beat taking another ordinary step on eight confirmation walls and tied on two. The first set had nine wins and one tie. This comparison isolates which design received the extra test.",
    11.1,
)
y = sub(
    y,
    "An important failure remains",
    "On wall 011, both rules missed design 011-20 near 117% of the reference limit. They agreed on the fourth test, so the extra test never ran. The chosen design had 42.2% excess. Always testing five reduced the worst miss on this set to 26.5%, at greater cost.",
    11.1,
)
y = para(
    y,
    "The preferred rule minimizes average excess under a limited testing budget. These results do not establish surgical suitability or clinical safety.",
    10.5,
    co=mut,
)
end(y)
y = top(
    2,
    "Architecture",
    "How the selector makes a decision",
    "The input is a set of candidate baffles on one fixed wall, plus a limit for passage B. The neural model estimates both pressure drops. A separate rule decides what to simulate.",
)
y = sub(
    y,
    "1    Represent both routes",
    "Divide each passage into 28 ordered sections. Each section records 18 features, including width, position, openings and the shape of the gap. A 28 × 28 table records where sections of the two passages occupy the same part of the wall.",
    11.1,
)
y = sub(
    y,
    "2    Predict how each candidate compares with a reference",
    "Three small graph networks, each with 3,990 parameters, pass information along neighboring sections. Between the second and third steps, the paths exchange features where they overlap. Each network learns both pressure drops and their changes from a reference design.",
    11.1,
)
y = sub(
    y,
    "3    Simulate and update",
    "First test the baffle leaving the largest minimum area in passage B. Correct the estimates using past prediction errors, giving more weight to similar designs. For B, the starting prediction combines 75% neural and 25% grid resistance estimates on a log scale.",
    11.1,
)
y = sub(
    y,
    "4    Decide whether an extra test is worth it",
    "After three tests, choose the ordinary fourth candidate. Also look just above the predicted B limit. A challenger must have a better predicted A than the confirmed best and any predicted qualifying alternative. Test it only if half an estimated error scale brings B within the limit.",
    11.1,
)
txt(44, y, "What happened when a component was removed?", 13, "B", navy)


def component(m, l):
    return [l] + ["%.2f%%" % float(d[m]["avg"]) for d in (a, b)]


y = table(
    y + 12,
    ["Four-test comparison", "First set excess", "Confirmation excess"],
    [
        component(m, l)
        for m, l in [
            ("full", "Full four-test model"),
            ("no_exchange", "Remove cross-route exchange"),
            ("no_relative", "Remove reference-relative training"),
            ("no_local", "Update from first observation only"),
            ("no_grid", "Remove grid estimate"),
        ]
    ],
    [54, 390, 556],
)
y = para(
    y,
    "Exchange and relative training improved pooled averages, but their individual benefits varied by wall. The grid had mixed four-test results. With the optional fifth test, dropping it raised confirmation excess from 0.46% to 0.52% and increased the rate of large misses.",
    10.3,
    co=mut,
)
end(y)
y = top(
    3,
    "Evidence",
    "Where the result holds",
    "The networks were trained on 102 original examples from three wall samples. Two new batches supplied 480 different shapes on 20 additional MRI-derived local walls. All 960 route solves passed the numerical checks.",
)
txt(44, y, "First set    /    10 walls, 24 designs per wall", 13.6, "B", navy)
y = tbl(
    y + 12,
    a,
    [
        ("both", "Test both on disagreement"),
        ("matched", "Ordinary fifth, same cost"),
        ("full", "Original four tests"),
        ("geometry_tuned", "Tuned geometry, four"),
    ],
)
y = sub(
    y,
    "What the neural network added",
    "At four tests each, the full model beat the preselected geometry rule on seven of ten walls in the first set and ten of ten in confirmation. We set an eight-wall requirement, so only the second set passed. A different geometry rule beat the network on four confirmation walls.",
    11,
)
y = sub(
    y,
    "The answer changes with the limit",
    "We weighted all limits from 100% to 160% of the first measured B equally, then averaged walls equally. Within the narrower 100–125% range, tuned geometry beat the original four-test model on both sets. In confirmation, always testing five ordinary choices averaged 0.11% excess versus 0.44% for the optional fifth.",
    11,
)
y = sub(
    y,
    "Why a prediction can still be wrong",
    "The error scale combines disagreement among networks, local prediction errors and a minimum allowance. After four tests, the earlier 90% ranges covered 95.7% of A values and 88.1% of B values in confirmation. Use these ranges to guide exploration. They cannot certify a design.",
    11,
)
y = sub(
    y,
    "Limits of the experiment",
    "The local walls use standardized artificial openings. The two batches shared 148 starting templates with different adjustments. Each design had one fixed-flow simulation per passage in dimensionless units. Real patient-specific openings, changing flow and numerical resolution still need testing.",
    11,
)
y = para(
    y,
    "Source data adapted from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2, CC BY 4.0. Reproduction files include the decision rules, raw solver records, model weights and recorded selection paths.",
    9.5,
    co=mut,
)
end(y)
c.save()
