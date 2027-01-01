import csv, numpy as np


def summarize():
    with open("paired_results.csv") as f:
        rows = list(csv.DictReader(f))
    sets = {
        name: {
            int(r["id"]): r
            for r in rows
            if r["model"] == name and r["group"].startswith("joint")
        }
        for name in ("fine", "paired_control", "paired_agree")
    }
    assert all(len(q) == 6 for q in sets.values())
    base = {i for i, v in sets["fine"].items() if v["rim_mm"]}
    common = {
        i for i in sets["fine"] if all(q[i]["max_movement_mm"] for q in sets.values())
    }
    print(
        "Original returns",
        sorted(base),
        "Complete movements across all models",
        sorted(common),
    )
    with open("summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "model returns mean_all_returned_mm original_returns_retained mean_original_returns_mm complete_probes_of_6 usable_windows_of_42 mean_common_max_movement_mm unflagged_returns_of_2".split()
        )
        for name, q in sets.items():
            returned = {i for i, v in q.items() if v["rim_mm"]}

            def mean(ids, key="rim_mm"):
                return np.mean([float(q[i][key]) for i in sorted(ids)])

            row = [
                name,
                len(returned),
                mean(returned),
                len(base & returned),
                mean(base & returned),
                sum(bool(v["max_movement_mm"]) for v in q.values()),
                sum(int(v["usable_locations"]) for v in q.values()),
                mean(common, "max_movement_mm"),
                sum(
                    r["status"] == "candidate"
                    for r in rows
                    if r["model"] == name and r["group"] == "no_VSD_flag"
                ),
            ]
            print(row)
            w.writerow(row)
    a = np.loadtxt("boundary.csv", skiprows=1, delimiter=",")
    assert len(a) == 26 and np.isfinite(a).all()
    print("Boundary medians", np.median(a, 0), "above spacing", sum(a[:, 2] > a[:, 4]))


if __name__ == "__main__":
    summarize()
