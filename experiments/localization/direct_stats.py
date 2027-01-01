"""Summaries using the same patient subset for matched errors."""

from pathlib import Path
import csv, numpy as np


def avg(a):
    return float(np.mean(a)) if a else ""


def summary():
    with open("direct_cases.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 12 * 11
    methods = list(dict.fromkeys((r["name"], r["seed"]) for r in rows))
    groups = [("joint", ["joint", "joint_dev"]), ("other", ["other_VSD"])]
    with open("direct_summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "cohort name seed mean_center_mm within_radius n_center angle_deg radius_mae_mm circle_mm returned all_returned_mm retained_original_n retained_original_mm unflagged_returns unknown_returns".split()
        )
        for label, gs in groups:
            original = {
                r["id"]
                for r in rows
                if r["name"] == "cascade"
                and r["group"] in gs
                and r["status"] == "candidate"
            }
            for name, seed in methods:
                allr = [r for r in rows if r["name"] == name and r["seed"] == seed]
                here = [r for r in allr if r["group"] in gs]
                assert len(here) == (6 if label == "joint" else 3)

                def vals(key):
                    return [float(r[key]) for r in here if r[key]]

                kept = [
                    float(r["contour_mm"])
                    for r in here
                    if r["id"] in original and r["contour_mm"]
                ]
                results = [
                    label,
                    name,
                    seed,
                    avg(vals("center_mm")),
                    sum(vals("within_radius")),
                    len(vals("center_mm")),
                    avg(vals("normal_deg")),
                    avg(vals("radius_error_mm")),
                    avg(vals("initial_circle_mm")),
                ]
                if name in ("position", "global"):
                    results += [""] * 6
                else:
                    count = lambda group: sum(
                        r["group"] == group and r["status"] == "candidate" for r in allr
                    )
                    results += [
                        len(vals("contour_mm")),
                        avg(vals("contour_mm")),
                        len(kept),
                        avg(kept),
                        count("no_VSD_flag"),
                        count("unknown"),
                    ]
                w.writerow(results)
                if label == "joint":
                    print(
                        *[round(x, 2) if isinstance(x, float) else x for x in results]
                    )
    with open("direct_average.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "cohort model center_mean_mm mean_within_radius avg_n_returned matched_across_all_runs_n mean_error_matched_across_all_runs_mm".split()
        )
        for label, gs in groups:
            cases = {r["id"] for r in rows if r["group"] in gs}
            complete = cases - {
                r["id"] for r in rows if r["group"] in gs and r["status"] == "review"
            }
            for m in dict.fromkeys(r["name"] for r in rows):
                z = [r for r in rows if r["group"] in gs and r["name"] == m]
                ns = len({r["seed"] for r in z})

                def read(key):
                    return [float(r[key]) for r in z if r[key]]

                joint = [
                    float(r["contour_mm"])
                    for r in z
                    if r["id"] in complete and r["contour_mm"]
                ]
                res = [
                    label,
                    m,
                    avg(read("center_mm")),
                    sum(read("within_radius")) / ns,
                ]
                if m in ("position", "global"):
                    res += [""] * 3
                else:
                    res += [len(read("contour_mm")) / ns, len(complete), avg(joint)]
                w.writerow(res)


if __name__ == "__main__":
    summary()
