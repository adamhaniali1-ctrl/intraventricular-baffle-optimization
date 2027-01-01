from pathlib import Path
import numpy as np, json, csv


def tab(s):
    return list(csv.DictReader(open("S1_" + s + ".csv")))


g = tab("targets")
z = np.load("S1_geometry.npz", allow_pickle=False)
assert len(g) == 102 and z["ids"].tolist() == [
    r["study"] + "|" + r["design"] for r in g
]
assert z["gap"].shape == z["gap_alt"].shape == (102, len(z["xy"]))
assert z["faces"].max() < len(z["xy"])
for name in z.files:
    if name != "ids":
        assert np.isfinite(z[name]).all()
files = [json.load(open(p)) for p in Path("runs").glob("*.json")]
assert len(files) == 480 and sum(a["tag"] == "recheck" for a in files) == 24
assert all(
    i["steps"] > 0
    and i["passed"]
    and abs(i["flux_err"]) < 0.001
    and i["mach"] < 0.15
    and i["discard"] < 0.01
    for i in files
)
for k in ["000", "025", "035"]:
    hits = sorted(
        [a for a in g if a["study"] == k],
        key=lambda a: (-float(a["min_area_B"]), a["design"]),
    )
    assert len(hits) == 34
    for row in tab("pressure_sweep"):
        if row["study"] != k or row["policy"] != "room":
            continue
        subset = lambda group: [
            float(x["A"]) for x in group if float(x["B"]) <= float(row["ceiling"])
        ]
        full = subset(hits)
        sel = subset(hits[:4])
        assert len(full) == int(row["qualified"]) and len(sel) == int(row["picked_ok"])
        if sel:
            assert (
                abs(100 * (min(sel) / min(full) - 1) - float(row["excess_pct"]))
                < 0.00051
            )
    assert sum(1 for r in tab("room_picks") if r["study"] == k) == 4
print("Verified 480 records, 102 paired labels and meshes, 15 area-rule comparisons.")
