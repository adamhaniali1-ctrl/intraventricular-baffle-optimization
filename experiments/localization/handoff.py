"""Post hoc center intervention with the original shape, scale and localization gates."""

import numpy as np, csv, sys
from pathlib import Path
from fetch_orig import TEST
from evaluate_auto import case_group
from automatic import heart, load_locator, contact, finish_chart
from scan import load_scan
from targets import get_target
from mri import dist


def run(base):
    rows = []
    for i in TEST:
        V, A = load_scan(base / f"pat{i}_orig.nii.gz")
        c, w, strength, count = heart(V, A, load_locator("coarse"))
        local, d = contact(V, A, c, w, load_locator("fine"))
        for step in (0.0, 0.5, 1.0):
            out = dict(
                status="review",
                loop_ras_mm=None,
                requires_review=True,
                research_only=True,
            )
            new = None
            if local is not None:
                ctr = c + step * (local["c"] - c)
                new = dict(local, c=ctr, loop=local["loop"] + (ctr - local["c"]))
            if count < 8 or strength < 0.12:
                out["reason"] = "weak_localization"
            else:
                out, _ = finish_chart(V, A, new, d, out, c)
            rows.append((i, step, new, out))
        del V
        print("Predicted", i, flush=True)
    refs = {
        i: get_target(base, i)
        for i in TEST
        if case_group(i) in ("joint", "joint_dev", "other_VSD")
    }
    with open("handoff.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id group step center_mm starting_circle_mm status reason rim_mm".split()
        )
        for i, step, new, out in rows:
            e = c = r = None
            if new is not None and i in refs:
                t = refs[i]
                e = np.linalg.norm(new["c"] - t["c"])
                c = dist(new["loop"], t["loop"])[0]
                if out["status"] == "candidate":
                    r = dist(np.array(out["loop_ras_mm"]), t["loop"])[0]
            w.writerow(
                [i, case_group(i), step, e, c, out["status"], out.get("reason"), r]
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
