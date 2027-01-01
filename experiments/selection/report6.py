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
c = Canvas("Baffle-ML-Stage-6.pdf", pagesize=(W, H))
c.setTitle("Algorithm 3   /   Stage 6   /   Borderline baffles")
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
    txt(44, 36, "BAFFLE PLANNER     /     ALGORITHM 03     /     STAGE 6", 9, "B", sea)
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

r = read("holdout6_summary.csv")


def stats(label, d):
    return [
        label,
        "%.1f%%" % (float(d["exact"]) * 100),
        "%.2f%%" % float(d["avg"]),
        "%.2f%%" % (100 * float(d["large"])),
        "%.1f%%" % float(d["worst"]),
    ]


y = top(
    1,
    "Decision",
    "Which baffles deserve a simulation?",
    "Keep Stage 5 as the default for four simulations. Letting a borderline design take the last slot improved average performance but caused more misses above 10%.",
)
y = (
    note(
        y,
        "How to read the test",
        "The selector tries to minimize the simulated pressure drop through the baffle (A) while keeping the drop through the remaining passage (B) under a chosen limit. Each design costs two flow solves. Only a simulated result can qualify.",
    )
    + 22
)
txt(44, y, "Four designs tested out of 34 per chamber", 14, "B", navy)
y = table(
    y + 13,
    ["Set C  /  102 new designs", "Exact best", "Mean excess", "Over 10%", "Worst"],
    [
        stats(l, r[i])
        for i, l in [
            (1, "Stage 5"),
            (0, "Revised fourth choice"),
            (3, "Geometry, tuned for mean"),
            (2, "Geometry, original rule"),
        ]
    ],
    [54, 290, 392, 485, 556],
)
y = (
    para(
        y,
        "Exact best measures how often the four tests included the best qualifying design. Excess measures how much higher the chosen A was than the best achievable A in that pool. All four methods found a qualifying option whenever one existed.",
        10.6,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "Why the default stays the same",
    "Before scoring set C, we required a lower average, no loss in exact selections and no increase in either the frequency or severity of large misses. The revision passed every condition except frequency. A milder worst case can coexist with more frequent moderate errors.",
)
y = sub(
    y,
    "Where the neural model helped",
    "On set C, the revised model beat the best geometry rule from development on average excess. The simpler method still did better in chamber 025, with 1.93% versus 2.76%. On a second set the methods tied. A consistent neural advantage remains unproven.",
)
y = sub(
    y,
    "What these percentages cover",
    "We varied the B limit from 95% to 120% of each benchmark. We measured the length of each interval where the result stayed the same, excluded limits that no design could meet and weighted the three chambers equally. Worst is the largest excess on any such interval.",
)
y = para(
    y,
    "All measurements are dimensionless and come from simplified flow models. The percentages describe a range of limits in three familiar chambers. They do not estimate outcomes for patients.",
    10.5,
    co=mut,
)
end(y)
y = top(
    2,
    "Mechanism",
    "A small prediction error can cost a lot",
    "For the worst miss in each of nine earlier chamber and design combinations, the winning baffle looked over the limit at the first prediction. In simulation it qualified.",
)
y = sub(
    y,
    "What changed on the fourth choice",
    "The first test uses the design with the most room for the second passage. After every test the model corrects its predictions most strongly for similar shapes. The next two tests follow Stage 5, preferring the lowest predicted A among designs expected to qualify.",
)
y = sub(
    y,
    "When to test a borderline design",
    "If a tested design qualifies, the new rule can spend slot four on a design predicted to exceed the B limit by less than half its estimated error scale in log space. It must offer lower predicted A than the confirmed best and any predicted qualifying alternative. The actual limit stays fixed.",
)
txt(44, y, "Chamber 035    /    Design 5/C102    /    Set C", 13, "B", navy)
y += 20
rect(44, y, 524, 142, "#F0F5F7")
xx = lambda z: 196 + (z - 0.315) / 0.016 * 297
cap = 0.32139336
stroke(xx(cap), y + 27, xx(cap), y + 112, navy, 1)
txt(xx(cap), y + 17, "B limit  0.3214", 10, "B", navy, True)
for i, (label, val, col) in enumerate(
    [
        ("Predicted B", 0.32773743, red),
        ("Exploration cutoff*", 0.31953888, blue),
        ("Simulated B", 0.31998879, sea),
    ]
):
    v = y + 40 + i * 30
    txt(56, v + 3, label, 10.5, "B", ink)
    stroke(196, v, 493, v, line, 0.7)
    c.setFillColor(HexColor(col))
    c.circle(xx(val), H - v, 4, stroke=0, fill=1)
    txt(554, v + 3, "%.4f" % val, 10.5, "B", col, True)
txt(
    56,
    y + 129,
    "* Prediction reduced by half an error scale to decide whether to test the design.",
    9.6,
    "R",
    mut,
)
y += 167
y = sub(
    y,
    "The revised rule caught this one",
    "At a B limit of 0.3214, Stage 5 skipped 5/C102 and returned 1/C210 with A of 11.07. Testing 5/C102 revealed an A of 7.16 and a B below the limit. With unrounded values, the original choice had 54.7% more A than the best option.",
)
y = sub(
    y,
    "The same change also created a miss",
    "At a different limit, near 116.44% of the benchmark in this chamber, Stage 5 would have tested 5/C102. The revision used that slot on 8/C043 instead and returned 8/C117, with 22.9% excess. Testing both fourth choices would recover 5/C102 here.",
)
y = sub(
    y,
    "How the model estimates its error",
    "Three neural networks predict each design. The planner combines their disagreement with the variation in past errors on similar designs and a minimum error allowance. Earlier simulations set separate ranges for A and B. The half-scale rule only guides exploration.",
    11,
)
end(y)
y = top(
    3,
    "Checks and limits",
    "What an extra simulation buys",
    "When the two rules disagree after three observations, we can test both proposed fourth choices. This idea came from inspecting set C, so its results there are exploratory.",
)
five = read("freshC_five_summary.csv")
y = table(
    y,
    ["Set C strategy", "Tests¹", "Exact best", "Mean excess", "Over 10%", "Worst"],
    [
        [l, "%.2f" % float(five[i]["count"]), *stats(l, five[i])[1:]]
        for i, l in [
            (0, "Stage 5"),
            (2, "Test both choices"),
            (3, "Extra ordinary test²"),
            (4, "Always test five"),
        ]
    ],
    [54, 244, 326, 417, 494, 556],
)
y = (
    para(
        y,
        "¹ Average designs tested across qualifying limits.  ² Same trigger and cost as testing both, with Stage 5 choosing the fifth after observing the fourth. All strategies retain measured qualifying options.",
        10.2,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "A second set could not confirm the benefit",
    "Set D had 24 new designs per chamber. Only two, three and four designs respectively could qualify even at the loosest limit. Stage 5, the revision and the tuned geometry rule all recovered every best choice. The tie held on a second wall shape for each chamber. Keep the extra test experimental.",
    11,
)
y = sub(
    y,
    "Did the uncertainty estimates improve?",
    "We estimated error ranges from 306 earlier designs. After the first test on set C, coverage of a target 90% range rose from 79.8% to 89.9% for A and from 87.9% to 88.9% for B. Wider ranges helped. After four tests the A range covered 94.2% and scored worse for width and misses combined.",
    11,
)
y = sub(
    y,
    "The warning missed too many errors",
    "A review flag checked for an untested alternative predicted to reduce A enough to avoid a miss above 10%, with a plausible B under the limit. It flagged 36.4% of the range and caught only 44.6% of large misses. An absent warning provides little reassurance.",
    11,
)
y = sub(
    y,
    "Scope and next decision",
    "We ran 492 new route solves on 174 distinct designs, including a repeat of set D on altered walls. All used the same three MRI-derived local chambers with artificial openings. The next test needs unseen chamber shapes with more competing feasible designs before changing the default.",
    11,
)
y = para(
    y,
    "Source data adapted from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2, CC BY 4.0. The archive contains the decisions, solver, inputs, error ranges and 2,310 replay checks.",
    9.5,
    co=mut,
)
end(y)
c.save()
