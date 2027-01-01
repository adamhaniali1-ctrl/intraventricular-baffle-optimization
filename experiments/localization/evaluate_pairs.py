from pathlib import Path
import csv, sys, numpy as np, torch
from automatic import heart, refine_location, load_locator
from evaluate_auto import case_group
from targets import get_target
from fetch_orig import TRAIN, TEST
from scan import load_scan
from robustness import probe
from mri import dist

NAMES = ("fine", "paired_control", "paired_agree")


def run(base):
    runs = []
    for name in ("coarse", *NAMES):
        ids = torch.load(name + ".pt", map_location="cpu", weights_only=True)["ids"]
        assert set(ids) <= set(TRAIN) and not set(ids) & set(TEST)
    for i in TEST:
        V, A = load_scan(base / f"pat{i}_orig.nii.gz")
        c, w, h, count = heart(V, A, load_locator("coarse"))
        for name in NAMES:
            model = load_locator(name)
            r, info = probe(V, A, c, w, model)
            out, _ = refine_location(V, A, c, w, h, count, model)
            runs.append((i, name, c, r, info, out))
        print(i, flush=True)
        del V
    refs = {
        i: get_target(base, i)
        for i in TEST
        if case_group(i) in ("joint", "joint_dev", "other_VSD")
    }
    with open("paired_results.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            "id group model status reason coarse_mm local_mm usable_locations max_movement_mm rim_mm hd95_mm".split()
        )
        for i, name, c, r, info, out in runs:
            t = refs.get(i)
            coarse = local = None
            metrics = (None, None)
            if t is not None:
                coarse = np.linalg.norm(c - t["c"])
                if r is not None:
                    local = np.linalg.norm(r["c"] - t["c"])
                if out["loop_ras_mm"] is not None:
                    metrics = dist(t["loop"], np.array(out["loop_ras_mm"]))
            writer.writerow(
                [
                    i,
                    case_group(i),
                    name,
                    out["status"],
                    out.get("reason"),
                    coarse,
                    local,
                    info["usable_locations"],
                    info["max_movement_mm"],
                    *metrics,
                ]
            )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
