"""Development-fold comparison on the 48 fitting subjects, separate from the 12."""

import numpy as np, torch, csv, sys
from pathlib import Path
from fetch_orig import TRAIN, TEST
from folds import split
from direct import Direct
from predict_direct import locate
from scan import D
from scipy.stats import rankdata

NAMES = ["global", "plain", "free", "opposed"]


def run(cache, labels, maps):
    predicted = {}
    for j, exclude in enumerate(split()):
        ids = sorted(set(TRAIN) - set(exclude))
        models = {}
        for name in NAMES:
            f = f"coarse_{j}" if name == "global" else f"f{j}_{name}_752"
            state = torch.load(
                "folds_cache/" + f + ".pt", map_location="cpu", weights_only=True
            )
            assert sorted(state["ids"]) == ids and not (set(ids) & set(TEST + exclude))
            if name == "global":
                continue
            m = Direct(name)
            m.load_state_dict(state["weights"])
            models[name] = m.eval().to(memory_format=torch.channels_last_3d)
        for i in exclude:
            with np.load(cache / f"{i}.npz") as c, np.load(maps / f"{i}.npz") as a:
                x = c["x"]
                # T is the scanner transform of the full-volume coarse grid.
                d = {"global": (a["C"], float(a["maps"][3].max()))}
                for name, m in models.items():
                    r, stats = locate(x, a["T"], D, m)
                    d[name] = r["c"], stats["center_peak"]
                predicted[i] = j, d
        print("Predicted development fold", j, flush=True)
    assert sorted(predicted) == TRAIN
    with open("fold_cases.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id fold model contact_proxy peak center_mm ref_radius_mm within_radius".split()
        )
        for i in TRAIN:
            j, answers = predicted[i]
            with np.load(labels / f"{i}.npz") as t:
                for name, (c, peak) in answers.items():
                    e = r = h = None
                    if t.files:
                        e = np.linalg.norm(c - t["c"])
                        r = np.median(t["r"])
                        h = int(e <= r)
                    w.writerow([i, j, name, int(bool(t.files)), peak, e, r, h])


def summary():
    with open("fold_cases.csv") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 48 * 4
    with open("fold_summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "name mean_center_mm median_center_mm within_reference_radius_of_26 peak_proxy_auc above_threshold_of_22_without_proxy fold0_mm fold1_mm fold2_mm".split()
        )
        for name in NAMES:
            q = [r for r in rows if r["model"] == name]
            e = np.array([float(r["center_mm"]) for r in q if r["center_mm"]])
            h = np.array([int(r["within_radius"]) for r in q if r["center_mm"]])
            y = np.array([bool(int(r["contact_proxy"])) for r in q])
            score = np.array([float(r["peak"]) for r in q])
            assert len(e) == 26 and len(score) == 48
            auc = (rankdata(score)[y].sum() - 26 * 27 / 2) / (26 * 22)
            vals = [
                name,
                e.mean(),
                np.median(e),
                h.sum(),
                auc,
                (score[~y] >= 0.12).sum(),
            ]
            for j in range(3):
                vals.append(
                    np.mean(
                        [
                            float(r["center_mm"])
                            for r in q
                            if r["center_mm"] and int(r["fold"]) == j
                        ]
                    )
                )
            w.writerow(vals)
            print(name, np.round(vals[1:], 3))
    with open("fold_contrasts.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "model minus_control mean_delta_mm better_of_26 descriptive_lo descriptive_hi".split()
        )
        for name, control in [
            ("opposed", "free"),
            ("opposed", "plain"),
            ("opposed", "global"),
            ("plain", "global"),
            ("free", "global"),
        ]:

            def series(m):
                return {
                    int(r["id"]): float(r["center_mm"])
                    for r in rows
                    if r["model"] == m and r["center_mm"]
                }

            a, b = series(name), series(control)
            delta = np.array([a[i] - b[i] for i in sorted(a)])
            rng = np.random.default_rng(128)
            interval = np.percentile(
                rng.choice(delta, (10000, len(delta))).mean(1), [2.5, 97.5]
            )
            w.writerow([name, control, delta.mean(), (delta < 0).sum(), *interval])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        run(*map(Path, sys.argv[1:]))
    summary()
