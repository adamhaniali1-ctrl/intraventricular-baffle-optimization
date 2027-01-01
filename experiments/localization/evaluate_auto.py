"""All scan-only predictions are completed before opening evaluation masks."""

import json, csv, sys, hashlib
from pathlib import Path
import numpy as np
import torch
from automatic import calculate, load_locator
from fetch_orig import TRAIN, TEST
from scan import load_scan
from mri import dist, rim


def case_group(i):
    if i in (20, 31, 42, 49):
        return "joint"
    if i in (38, 48):
        return "joint_dev"
    if i in (27, 56):
        return "no_VSD_flag"
    return "unknown" if i == 59 else "other_VSD"


def main(base):
    root = Path(__file__).resolve().parent
    hashes = json.loads((root / "orig_hashes.json").read_text())

    def read(name, mask=False):
        p = base / name
        assert hashlib.sha256(p.read_bytes()).hexdigest() == hashes[name]
        return load_scan(p, mask)

    for name in ("coarse", "fine"):
        train = torch.load(
            root / (name + ".pt"), weights_only=True, map_location="cpu"
        )["ids"]
        assert set(train) <= set(TRAIN) and not set(train) & set(TEST)
        print(name, len(train), "training cases", flush=True)
    nets = (load_locator("coarse"), load_locator("fine"))
    predictions = {}
    for i in TEST:
        V, A = read(f"pat{i}_orig.nii.gz")
        out, d = calculate(V, A, nets)
        predictions[i] = (out, d, V.shape, A)
        del V
        print(i, out["status"], out.get("reason", ""), flush=True)
    rows = []
    for i in TEST:
        out, d, shape, A = predictions[i]
        g = case_group(i)
        metrics = [""] * 5
        if g in ("joint", "joint_dev", "other_VSD") and out["status"] == "candidate":
            M, B = read(f"pat{i}_orig_seg.nii.gz", True)
            assert shape == M.shape and np.allclose(A, B)
            idx = np.where(M > 0)
            lo = np.array([x.min() for x in idx])
            hi = np.array([x.max() + 1 for x in idx])
            T = np.eye(4)
            T[:3, 3] = lo
            target = rim(M[tuple(slice(l, h) for l, h in zip(lo, hi))], B @ T)
            del M
            if target is not None:
                q = np.asarray(out["loop_ras_mm"])
                assert q.shape == (64, 3)
                metrics = [
                    np.linalg.norm(target["c"] - d["center"]),
                    dist(target["loop"], d["circle"])[0],
                    dist(target["loop"], d["corrected_circle"])[0],
                    *dist(target["loop"], q),
                ]
        rows.append(
            [
                i,
                g,
                out["status"],
                out.get("reason", ""),
                out.get("correction", ""),
                *metrics,
            ]
        )
    with open("automatic_results.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id group status reason correction coarse_center_mm starting_circle_mm corrected_circle_mm final_mm hd95_mm".split()
        )
        w.writerows(rows)
    for label in ["joint", "joint_dev", "other_VSD", "no_VSD_flag", "unknown"]:
        values = [a for a in rows if a[1] == label]
        d = [a[-2] for a in values if a[-2] != ""]
        print(
            label,
            sum(a[2] == "candidate" for a in values),
            "/",
            len(values),
            "mean",
            np.mean(d) if d else "-",
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
