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
c = Canvas("Baffle-Architecture-Final.pdf", pagesize=(W, H))
c.setTitle("Algorithm 3   /   Final architecture   /   Architecture decision")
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
    txt(
        44,
        36,
        "BAFFLE PLANNER     /     ALGORITHM 03     /     FROZEN MODEL",
        9,
        "B",
        sea,
    )
    txt(568, 36, tag.upper(), 9, "B", mut, True)
    stroke(44, 49, 568, 49, navy, 1)
    assert F.stringWidth(title, "B", 25) < 525, title
    txt(44, 86, title, 25, "B", navy)
    y = para(111, intro, 12.2, co=mut, lead=16.5)
    stroke(44, 749, 568, 749)
    txt(
        44,
        768,
        "28 DEC 2026     /     RESEARCH ONLY     /     NO CLINICAL VALIDATION",
        8.5,
        "B",
        mut,
    )
    txt(568, 768, "%02d   /   05" % n, 9, "B", navy, True)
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


from final_data import read, local
import numpy as np


def data(name):
    return {r["plan"]: r for r in read(name + "_summary.csv") if r["limit"] == "160"}


a, b = data("test"), data("rep")


def row(d, key, title):
    r = d[key]
    return [
        title,
        "%.2f" % float(r["queries"]),
        "%.2f%%" % (100 * float(r["exact"])),
        "%.2f%%" % float(r["mean"]),
        "%.2f%%" % (100 * float(r["large"])),
        "%.1f%%" % float(r["worst"]),
    ]


def tab(y, rows):
    return table(
        y,
        ["Rule", "Tests", "Best found", "Mean excess", "Over 10%", "Worst"],
        rows,
        [54, 237, 324, 419, 494, 556],
    )


def heading(y, s):
    txt(44, y, s, 13.7, "B", navy)
    return y + 12


y = top(
    1,
    "Decision record",
    "The final baffle selector",
    "Keep the Stage 7 graph and its optional fifth test. Add a measured flow profile and a separate record of what happens when the winning design is checked again.",
)
y = (
    note(
        y,
        "What the selector actually decides",
        "A is the simulated pressure drop through the baffle. B is the drop through the remaining passage. For a specified limit on B, the software returns the tested option with the lowest A that meets that limit. If no test qualifies, it reports no selection.",
    )
    + 24
)
y = heading(y, "Final comparison    /    12 new walls, 24 designs each")
y = tab(
    y,
    [
        row(b, "original", "Frozen selector"),
        row(b, "refit", "Locked challenger"),
        row(b, "frozenLinear", "Geometry, same rule"),
        row(b, "ledger", "Itemized model¹"),
        row(b, "original5", "Five ordinary tests"),
    ],
)
y = (
    para(
        y,
        "¹ Exploratory comparison. The itemized model had the lowest mean excess in this table. It also missed the exact best slightly more often than the frozen selector. It was outside the replacement comparison fixed before the final results were scored.",
        10.6,
        co=mut,
    )
    + 13
)
y = sub(
    y,
    "Why the original selector stayed",
    "The locked challenger won on seven walls, but increased average excess and the frequency of misses over 10%. The default found the best candidate in 648 of 732 wall and limit settings. It spent a fifth paired test in 169 settings.",
    11.1,
)
y = sub(
    y,
    "What those numbers mean",
    "Excess is the percent by which selected A exceeds the best qualifying A in the pool. Each wall contributes 61 related limits, from 100% through 160% of the reference B. These settings measure sensitivity to the limit. The test used 12 source walls, each with its own candidate pool.",
    11.1,
)
y = para(
    y,
    "Research software • Local MRI-derived surfaces, artificial openings, steady reduced-domain simulations and dimensionless pressure measurements. These tests do not establish patient benefit. This AI-assisted technical record is for review and reproduction.",
    10.3,
    co=mut,
)
end(y)
y = top(
    2,
    "Model specification",
    "From a shared wall to a tested choice",
    "The selector starts after candidate generation. The standalone implementation accepts one normalized wall, the inlet mask, one height map per patch and a numerical B limit.",
)
y = heading(y, "One candidate through the neural network")


def box(x, y, w, title, desc, shade):
    rect(x, y, w, 53, shade)
    txt(x + 10, y + 19, title, 11, "B", navy)
    txt(x + 10, y + 37, desc, 9.8, "R", mut)


box(44, y, 197, "Baffle passage A", "28 sections along the tunnel", "#e1f1ed")
box(371, y, 197, "Remaining passage B", "28 sections across the tunnel", "#e6eff7")
for xx in [143, 469]:
    stroke(xx, y + 53, xx, y + 72, sea, 1.4)
box(
    44,
    y + 72,
    524,
    "Shared graph encoder    /    three neighboring-section updates",
    "Between updates two and three, a 28 × 28 overlap map lets each route use features from the other.",
    "#eef2f5",
)
for xx in [143, 469]:
    stroke(xx, y + 125, xx, y + 143, sea, 1.4)
box(44, y + 143, 245, "Estimate A", "Geometry estimate + learned correction", "#e1f1ed")
box(
    323,
    y + 143,
    245,
    "Estimate B",
    "75% graph + 25% grid estimate in log units",
    "#e6eff7",
)
y += 222
y = sub(
    y,
    "Learn differences between designs",
    "Each section carries 18 geometry features. Three networks with 3,990 parameters each learn from 102 original examples on three walls. They learn absolute log pressure drops and differences from the reference. The two routes can exchange information about the space each patch occupies.",
    11,
)
y = sub(
    y,
    "Spend the first three tests",
    "First simulate the design with the largest minimum remaining cross-section in B. After each result, borrow more of its prediction error for similar shapes. Prefer the lowest predicted A that meets B. If none looks eligible, try the lowest predicted B.",
    11,
)
y = sub(
    y,
    "Choose the fourth and sometimes the fifth",
    "An ordinary choice competes with a design predicted just above the B limit. The alternative must improve on both the best tested A and the best predicted eligible A. It gets a test only if subtracting half a local error scale from predicted log B brings it within the limit. Keep both choices if they differ and five tests are allowed.",
    11,
)
y = para(
    y,
    "The final comparison always uses the original B limit and simulated results. A strict four-test budget keeps the ordinary choice. Each test requires two separate flow solves.",
    10.5,
    co=mut,
)
end(y)
y = top(
    3,
    "Itemized loss experiment",
    "What the local labels taught the model",
    "A simulator can measure a pressure difference and estimate where fluid motion dissipates energy. Those are different quantities. We tested whether teaching the second task improved the first.",
)
y = heading(y, "Wall 032    /    Candidate 032-14    /    Passage A")
profile = local(32, [14])[0, 0] * 100
for level in [0, 5, 10, 15, 20]:
    v = y + 126 - level * 6
    stroke(76, v, 560, v, line, 0.6)
    txt(67, v + 3, str(level) + "%", 9, "R", mut, True)
for i, x in enumerate(profile):
    rect(
        80 + i * 34.2,
        y + 126 - x * 6,
        25,
        x * 6,
        sea if i == profile.argmax() else "#83bdb5",
    )
    txt(92 + i * 34.2, y + 141, str(i + 1), 9, "R", mut, True)
y = (
    para(
        y + 164,
        "Each bar shows the share of estimated viscous dissipation in one of 14 sections. The calculation uses the solver’s velocity field. A peak can reflect the imposed opening or the numerical grid.",
        10.3,
        co=mut,
    )
    + 13
)
y = heading(y, "How much of the profile was assigned to the wrong section?")


def tv(tag, name):
    v = [
        float(r["tv"])
        for r in read(tag + "_prediction.csv")
        if r["mode"] == name and r["n"] == "10"
    ]
    return "%.1f%%" % (100 * np.mean(v))


y = table(
    y,
    ["Training objective", "First 10 walls", "Final 12 walls"],
    [
        [label, tv("test", mode), tv("rep", mode)]
        for mode, label in [
            ("sum", "Itemized sum, totals only"),
            ("sum_local", "Itemized sum, local labels"),
            ("aux", "Graph with separate local output"),
        ]
    ],
    [54, 417, 556],
)
y = (
    para(
        y,
        "The metric is half the sum of absolute differences between the predicted and simulated section shares. Zero means the profiles match. These results use 120 training designs across ten walls and three training seeds.",
        10.4,
        co=mut,
    )
    + 12
)
y = sub(
    y,
    "Why the final map comes from simulation",
    "Local labels improved the profile. At four tests, the itemized model had 1.18% mean excess versus 0.73% for the matched graph on the first set. On the final set the order reversed, 1.24% versus 1.85%. The default displays the velocity-derived profile for tested designs and makes no location claim for untested ones.",
    11,
)
end(y)
y = top(
    4,
    "Failure analysis",
    "How a good average can hide a bad choice",
    "On wall 036, the limit was 0.35557. The selector tested four designs. Both rules agreed on the fourth choice, so no extra test was triggered.",
)
y = table(
    y,
    ["Order", "Design", "Drop A", "Drop B", "Within limit"],
    [
        ["First reference", "036-23", "13.1094", "0.3119", "Yes"],
        ["Second", "036-22", "11.6376", "0.3106", "Yes"],
        ["Third, selected", "036-21", "11.2235", "0.3491", "Yes"],
        ["Fourth", "036-16", "6.4603", "0.3681", "No"],
        ["Untested best", "036-20", "7.8352", "0.3551", "Yes"],
    ],
    [54, 254, 354, 453, 556],
)
y = (
    note(
        y,
        "The largest miss was 43.24%",
        "Design 036-20 just met the limit. The model never tested it. Agreement between two rules cannot show that the rest of the pool has been ruled out. The full answer key is available only in this retrospective experiment.",
    )
    + 24
)
y = heading(y, "Sensitivity checks    /    Four walls, 12 designs each")
y = table(
    y,
    ["Change", "Median shift in A", "Median shift in B", "Winner changed¹"],
    [
        ["Finer flow grid", "5.4%", "0.85%", "60 / 231"],
        ["Partition moved up to 2%", "7.98%", "4.30%", "81 / 231"],
        ["Flow increased by 40%", "45.47%", "40.58%", "Different load"],
    ],
    [54, 321, 442, 556],
)
y = (
    para(
        y,
        "¹ Of 244 correlated settings for each geometric or numerical check, 231 retained at least one eligible option. The same B limit was used. A change of flow rate was evaluated separately. The partition shift is a controlled perturbation, not an estimate of segmentation error.",
        10.3,
        co=mut,
    )
    + 10
)
y = sub(
    y,
    "What the software reports",
    "The selector lists simulated qualifying options within 1% of the lowest observed A. Only 15 of 732 settings produced more than one name. It records repeat failures separately and leaves the nominal winner visible for audit. Each additional check costs another pair of solves.",
    11,
)
end(y)
y = top(
    5,
    "Reproducibility",
    "What was fixed before scoring",
    "The earlier model, development pools and independent comparisons answer different questions. Their results are reported separately. The project files preserve the checks used for each decision.",
)
y = sub(
    y,
    "Training and development",
    "The earlier model used 102 designs on walls 000, 025 and 035. New matched models used 12 designs on each of five or ten other walls. Ten development walls supported calibration and policy comparisons. Each refit used 150 training steps and the same three seeds.",
    11,
)
y = heading(y, "First held-out comparison    /    Ten walls")
y = tab(
    y,
    [
        row(a, "original", "Frozen selector"),
        row(a, "proposal", "Old weights, new rule"),
        row(a, "graph_full", "Refit, new rule¹"),
        row(a, "sum_local_full", "Itemized model¹"),
    ],
)
y = (
    para(
        y,
        "¹ Exploratory on this set. The new rule fits a Gaussian process to the observed errors and chooses by expected improvement weighted by the chance of meeting B. It adds a fifth test if the predicted gain exceeds 1% of the measured best.",
        10.4,
        co=mut,
    )
    + 13
)
y = sub(
    y,
    "Independent replication",
    "The refitted graph became the sole challenger on twelve more walls. Six pools used the earlier template bank and six used previously unused parent designs. The challenger had to win at least seven walls, reduce mean excess, avoid more large misses or failed searches, and use at most 0.10 extra paired tests on average. It missed two criteria.",
    11,
)
y = sub(
    y,
    "The geometry-only control still matters",
    "The frozen selector beat the same rule using scalar geometry on eight of twelve walls. Mean excess fell from 1.67% to 1.07%, but a paired wall bootstrap interval for the difference crossed zero. Under tighter limits the geometry control averaged 0.35% and the network 0.80%.",
    11,
)
y = sub(
    y,
    "What the surprise alarm detected",
    "The surprise alarm widened error ranges after unexpected measurements. With increased flow, the original model’s coverage after one test rose from 71.6% to 86.4%, while the mean log width nearly tripled. The alarm remains a diagnostic outside ranking.",
    11,
)
y = para(
    y,
    "The source archive includes 1,684 new route solves, training weights, matching controls, and a replay. Source surfaces adapted from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2, CC BY 4.0. AI-assisted software documentation for private review.",
    9.3,
    co=mut,
)
end(y)
c.save()
