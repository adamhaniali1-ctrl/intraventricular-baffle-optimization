from pathlib import Path
import json
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as F
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

P = Path(".")
for name, tag in [("R", "400Regular"), ("B", "700Bold")]:
    F.registerFont(TTFont(name, "source/base/IBMPlexSans_" + tag + ".ttf"))
W, H = 612, 792
c = Canvas("Baffle-ML-Stage-4.pdf", pagesize=(W, H))
c.setTitle("Algorithm 3   /   Stage 4   /   Comparing baffles in one chamber")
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
    txt(44, 36, "BAFFLE PLANNER     /     ALGORITHM 03     /     STAGE 4", 9, "B", sea)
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


import csv


def rows(n):
    return list(csv.DictReader(open(n + ".csv")))


D = {r["mode"]: r for r in rows("stress")}
G = {r["mode"]: r for r in rows("summary") if r["seed"] == "ensemble"}
cases = ["000", "025", "035"]


def pct(n):
    return f"{float(n):.2f}%"


y = top(
    1,
    "Development results",
    "Which baffle should go to simulation?",
    "Training the network to compare each candidate with a reference patch helped it find the best qualifying design more often. The original network still had a lower average penalty across the full range of pressure limits.",
)
y = (
    note(
        y,
        "Decision for Stage 5",
        "Keep the 3,990-parameter graph. Carry forward two ways to train it. Test how the planner chooses the next simulation when a promising patch falls near the pulmonary pressure limit. Leave the extra links and displacement layers out for now.",
    )
    + 22
)
txt(44, y, "Same budget of four designs in each chamber", 14, "B", navy)
data = [
    ("room", "Most pulmonary room"),
    ("score", "Calibrated geometry"),
    ("stage3", "Stage 3 training"),
    ("centered", "Reference training"),
]
y = table(
    y + 11,
    ["Selection method", "Best at fixed limits", "Best across range", "Mean extra A"],
    [
        [
            name,
            G[k]["best1"] + " / 13",
            f"{100*float(D[k]['exact']):.1f}%",
            pct(D[k]["conditional_excess"]),
        ]
        for k, name in data
    ],
    [54, 314, 449, 556],
)
y = (
    para(
        y,
        "A is the simulated drop inside the tunnel. B is the drop along the remaining pulmonary route. The best option has the lowest A among the 34 tested designs meeting the B limit. A shortlist succeeds when it contains that option. Mean extra A measures the percentage above that best value.",
        10.7,
        co=mut,
    )
    + 14
)
y = sub(
    y,
    "Why the 13 perfect choices need context",
    "There were three chambers and five pressure limits per chamber. Two settings had no qualifying design. One of our deliberately misaligned controls also found the best design in all 13 possible settings. A second check evaluated the full range between these limits. It exposed failures missed by the five fixed settings.",
)
y = sub(
    y,
    "How the comparison was run",
    "Each network trained on two chambers and predicted the third. We rotated the excluded chamber and averaged the log predictions of three random starts. We used 102 stored designs in total. Stage 3 refers to a newly trained version of the earlier architecture. The first simulation counts against the budget for both finalists.",
)
y = para(
    y,
    "These are exploratory results. All three chambers influenced development. Repeating a limit or changing a random seed does not add a new heart. The measured outcomes are dimensionless simulator results on local MRI-derived walls with artificial openings.",
    10.6,
    co=mut,
)
end(y)
y = top(
    2,
    "Model design",
    "Use one patch as a reference",
    "The same network can estimate how a design performs on its own and how much it changes the pressure drop compared with another patch in the same chamber.",
)
for i, (title, body) in enumerate(
    [
        (
            "Choose one reference using only geometry",
            "Pick the patch leaving the most minimum cross-sectional area for the pulmonary route. Obtain its two simulated pressure drops. That uses one of four evaluations.",
        ),
        (
            "Predict changes in both directions",
            "Read the 28 sections on each side. Keep the Stage 3 connection between corresponding regions. During training, penalize an incorrect pressure ratio to the reference. Also keep a smaller penalty on absolute error.",
        ),
        (
            "Use the reference to correct the scale",
            "Multiply each measured reference drop by its predicted candidate-to-reference ratio. If the reference drop is 10 and a patch is predicted to lower it by 20%, the adjusted estimate is 8. These are illustrative units.",
        ),
        (
            "Choose three more patches",
            "Among predicted qualifiers, select the lowest predicted A values. If too few qualify, fill the remaining slots with the lowest predicted B values. Use simulated outcomes for the final decision. Report a miss if none qualify.",
        ),
    ]
):
    rect(44, y, 30, 30, navy if i % 2 == 0 else sea)
    txt(52, y + 20, "0" + str(i + 1), 11, "B", "#FFFFFF")
    txt(88, y + 12, title, 13, "B", navy)
    y = para(y + 30, body, 11.3, 88, 475, ink, 15) + 16
y = sub(
    y,
    "What changed inside the model?",
    "The retained version adds a comparison during training and a reference calculation at prediction time. Its graph and trained parameter count stay the same. The original training method gets the same measured reference during comparison, so both methods have the same information.",
)
y = note(
    y,
    "Why a single simulation helps",
    "On the 99 remaining designs, average absolute percentage error for the reference-trained model fell from 12.55% to 7.49% on A and from 11.17% to 3.93% on B after adjustment. These are pressure errors. They differ from the extra drop incurred by a four-choice shortlist.",
)
end(y)
y = top(
    3,
    "Mechanism tests",
    "Which changes earned their complexity?",
    "We trained 16 variants, each on three chamber splits and three random starts. We also tried five simple comparison methods. Later variants were informed by earlier results on these same cases.",
)
y = sub(
    y,
    "1   Emphasize the places where patch movement matters",
    "We approximated each route with a grid of connected passages. At every location we calculated how much a tiny shift of the patch would change the resistance of each simplified passage. We used these sensitivities to weight sections and to link the two routes. We checked the derivatives against small numerical perturbations.",
)
y = sub(
    y,
    "2   Describe exactly where one design gains space",
    "For each candidate we subtracted the reference tunnel volume in every patch region. A gain in tunnel space is a loss of the same local volume on the other side. This signed map guided a neural update. It was possible for both simulated pressures to improve at once.",
)
txt(44, y, "Deliberately misplaced information served as a control", 13.5, "B", navy)
modes = [
    ("stage3", "Original graph"),
    ("separate", "No cross-route exchange"),
    ("both", "Sensitivity links and pooling"),
    ("shift", "Same, with shifted partners"),
    ("centered", "Reference training alone"),
    ("edit", "Reference plus displacement"),
    ("edit_shift", "Same, with shifted displacement"),
]
y = table(
    y + 10,
    ["Variant", "Best across range", "Mean extra A"],
    [
        [name, f"{100*float(D[k]['exact']):.1f}%", pct(D[k]["conditional_excess"])]
        for k, name in modes
    ],
    [54, 417, 552],
)
y = (
    para(
        y,
        "If correct spatial correspondence drove the benefit, deliberately shifting it should hurt. Both shifted controls performed at least as well on these two measures as their correctly aligned versions. We found no reason to retain either extra mechanism.",
        10.7,
        co=mut,
    )
    + 12
)
y = para(
    y,
    "The two routes share space, with separate flow solves. The simplified resistance calculation has no role as a clinical pressure measurement. The derivative check establishes correctness for the simplified equations only.",
    10.5,
    co=mut,
)
end(y)
y = top(
    4,
    "Stress test",
    "The cost of an occasional miss",
    "Each limit defines a different decision. We swept continuously from 95% to 120% of the original limit for each chamber and evaluated every interval where the shortlist and qualifying set stay constant.",
)


def value(k, case):
    return next(r for r in rows("continuous") if r["mode"] == k and r["study"] == case)


txt(44, y + 8, "Average extra tunnel pressure drop by chamber", 13.5, "B", navy)
for i, k in enumerate(cases):
    u = y + 38 + 59 * i
    txt(44, u + 12, k, 11.4, "B", navy)
    for j, (m, col) in enumerate([("stage3", blue), ("centered", sea)]):
        v = float(value(m, k)["conditional_excess"])
        yy = u + 20 * j
        rect(105, yy - 9, 51 * v, 13, col)
        txt(112 + 51 * v, yy + 1, pct(v), 10.5, "B", col)
y += 221
for x, t, col in [(44, "Stage 3 training", blue), (225, "Reference training", sea)]:
    rect(x, y - 8, 10, 10, col)
    txt(x + 17, y, t, 10, "B", col)
y += 27
y = sub(
    y,
    "Why keep both models?",
    "Reference training reduced average extra drop in 025 and 035, but its penalty rose substantially in 000. Both models had a worst interval with 59.6% excess in 025. A small error around the B limit can exclude a much better option. These are the cases the next simulation strategy should address.",
)
y = sub(
    y,
    "How to read the percentages",
    "We used the length of each interval as its weight, excluded the portions with no qualifying option and gave each chamber equal weight. This is an engineering sensitivity check, not a distribution of clinical preferences. Both finalists found at least one qualifying option throughout the feasible range.",
)
y = sub(
    y,
    "What remains unproven",
    "Individual reference-training runs found the best choice in 9, 11 or 13 of the 13 fixed settings. Test on new anatomies with independently checked flow and thresholds before drawing conclusions about reliability. Calibration of prediction intervals and automatic simulation selection remain open.",
)
y = para(
    y,
    "Data derived from Pace et al., HVSMR-2.0 (2024), doi.org/10.6084/m9.figshare.c.7074755.v2, CC BY 4.0. Methods, literature links, saved development weights and per-case results are in the experiment archive.",
    9.8,
    co=mut,
)
end(y)
c.save()
