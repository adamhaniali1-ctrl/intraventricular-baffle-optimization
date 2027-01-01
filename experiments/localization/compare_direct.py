"""All images are predicted before reference masks are scored. No patient images saved."""

from pathlib import Path
import csv, json, sys, hashlib
import numpy as np
from predict_direct import evaluate, SEEDS, MODES, model
from automatic import heart, contact, load_locator, refine_location
from scan import load_scan, coarse, D
from evaluate_auto import case_group
from targets import get_target
from fetch_orig import TEST, TRAIN
from mri import dist
import torch


def mean_position(cache):
    sites = []
    for i in TRAIN:
        with np.load(cache / f"{i}.npz") as a:
            h = a["y"][3]
            if h.max() > 0.1:
                sites.append(
                    np.average(
                        np.indices(h.shape).reshape(3, -1), axis=1, weights=h.ravel()
                    )
                    / (D - 1)
                )
    assert len(sites) == 26
    return np.mean(sites, axis=0)


def run(base, cache):
    hashes = json.loads(Path("orig_hashes.json").read_text())

    def verify(f):
        assert hashlib.sha256(f.read_bytes()).hexdigest() == hashes[f.name]

    for n in ("coarse", "fine"):
        assert set(
            torch.load(n + ".pt", map_location="cpu", weights_only=True)["ids"]
        ) <= set(TRAIN)
    refpos = mean_position(cache)
    runs = []
    for i in TEST:
        f = base / f"pat{i}_orig.nii.gz"
        verify(f)
        V, A = load_scan(f)
        x = coarse(V)
        global_net, local_net = load_locator("coarse"), load_locator("fine")
        c, w, h, count = heart(V, A, global_net)
        r, info = contact(V, A, c, w, local_net)
        out, _ = refine_location(V, A, c, w, h, count, local_net)
        runs.append(
            (
                i,
                "position",
                0,
                {},
                dict(c=A[:3, :3] @ (refpos * (np.array(V.shape) - 1)) + A[:3, 3]),
            )
        )
        runs.append((i, "global", 0, {}, dict(c=c)))
        runs.append((i, "cascade", 0, out, r))
        for name in MODES:
            for seed in SEEDS:
                out, r = evaluate(V, A, name, seed, x)
                runs.append((i, name, seed, out, r))
        del V
        print("Predicted", i, flush=True)
    refs = {}
    for i in TEST:
        if case_group(i) in ("joint", "joint_dev", "other_VSD"):
            verify(base / f"pat{i}_orig_seg.nii.gz")
            refs[i] = get_target(base, i)
            assert refs[i] is not None
    with open("direct_cases.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id group name seed center_mm reference_radius_mm within_radius normal_deg radius_error_mm initial_circle_mm status reason contour_mm hd95_mm".split()
        )
        for i, name, seed, out, r in runs:
            a = b = c = d = e = g = u = v = None
            if i in refs:
                t = refs[i]
                b = np.median(t["r"])
                if r is not None:
                    a = np.linalg.norm(t["c"] - r["c"])
                    c = int(a <= b)
                    if "n" in r:
                        d = np.degrees(np.arccos(np.clip(abs(t["n"] @ r["n"]), 0, 1)))
                        e = abs(b - r["r"][0])
                        g = dist(r["loop"], t["loop"])[0]
                if out.get("loop_ras_mm") is not None:
                    u, v = dist(np.array(out["loop_ras_mm"]), t["loop"])
            w.writerow(
                [
                    i,
                    case_group(i),
                    name,
                    seed,
                    a,
                    b,
                    c,
                    d,
                    e,
                    g,
                    out.get("status", "center_only"),
                    out.get("reason"),
                    u,
                    v,
                ]
            )
    with open("capacity.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "stored_locator_parameters", "used_locator_parameters"])
        w.writerow(["cascade", 239752, 239752])
        for m in MODES:
            net = model(m, SEEDS[0])
            n = sum(p.numel() for p in net.parameters())
            w.writerow([m, n, n - (216 if m in ("plain", "residual") else 8)])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
