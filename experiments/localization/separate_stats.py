"""Record actual and forced paired performance of the post hoc separate scorers."""

import csv, numpy as np
from review_selection import avg, write


def run():
    with open("choices.csv") as f:
        rows = list(csv.DictReader(f))
    with open("separate.csv") as f:
        control = {r["id"]: r for r in csv.DictReader(f)}
    out = []
    for group in dict.fromkeys(r["group"] for r in rows):
        g = [dict(r, new=control[r["id"]]) for r in rows if r["group"] == group]
        returned = [r for r in g if r["new"]["selected"] != "review"]
        assert all(not r["original_gate"] for r in returned)
        both = [
            r for r in g if not r["original_gate"] and r["anchor_mm"] and r["local_mm"]
        ]
        error = lambda r, key: (
            float(r[r["new"][key] + "_mm"]) if r[r["new"][key] + "_mm"] else None
        )
        same = [r for r in returned if r["local_mm"]]
        out.append(
            [
                group,
                len(g),
                len(returned),
                avg(error(r, "selected") for r in returned),
                len(same),
                avg(error(r, "selected") for r in same),
                avg(float(r["local_mm"]) for r in same),
                len(both),
                avg(error(r, "forced") for r in both),
                avg(float(r["local_mm"]) for r in both),
            ]
        )
    write(
        "separate_summary",
        "group n returned mean_mm shared_n shared_mm shared_original_mm both_n forced_mm original_mm",
        out,
    )


if __name__ == "__main__":
    run()
