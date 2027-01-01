"""Cache out-of-fold hypotheses before reading evaluation contours. Private work files only."""

import numpy as np, sys, torch, hashlib, json
from pathlib import Path
from proposals import generate, vectorize
from folds import split
from fetch_orig import TRAIN, TEST
from locator import Locator
from scan import load_scan
from automatic import load_locator
from targets import get_target
from evaluate_auto import case_group
from mri import dist
from functools import lru_cache

folds = {i: j for j, g in enumerate(split()) for i in g}


@lru_cache(None)
def models(j):
    m = []
    for name in ("coarse", "fine"):
        root = Path(__file__).resolve().parent
        path = (
            root / (name + ".pt") if j < 0 else root / "folds_cache" / f"{name}_{j}.pt"
        )
        d = torch.load(path, weights_only=True, map_location="cpu")
        ids = set(d["ids"])
        allowed = set(TRAIN) if j < 0 else set(TRAIN) - set(split()[j])
        assert ids <= allowed and not ids & set(TEST)
        if name == "coarse":
            assert ids == allowed
        else:
            assert len(ids) == (26 if j < 0 else (18 if j == 0 else 17))
        n = Locator()
        n.load_state_dict(d["weights"])
        m.append(n.eval().to(memory_format=torch.channels_last_3d))
    return m


def pack(p):
    x = vectorize(p)
    x["gate"] = p["gate"]
    for name in ["anchor", "local", "half"]:
        x["loop_" + name] = (
            p["items"][name]["loop"] if name in p["items"] else np.empty((0, 3))
        )
    return x


def predict(base, dest, ids, aug):
    manifest = json.loads(Path("orig_hashes.json").read_text())
    for i in ids:
        output = dest / f"{i}.npz"
        if output.exists():
            continue
        f = base / f"pat{i}_orig.nii.gz"
        assert hashlib.sha256(f.read_bytes()).hexdigest() == manifest[f.name]
        V, A = load_scan(f)
        records = [
            pack(p)
            for p in generate(V, A, models(folds.get(i, -1)), augment=aug, mid=True)
        ]
        del V
        data = {f"{j}_{k}": v for j, r in enumerate(records) for k, v in r.items()}
        tmp = dest / f"pending_{i}.npz"
        np.savez(tmp, total=len(records), **data)
        tmp.replace(output)
        print("Predicted", i, flush=True)


def load(dest, i):
    with np.load(dest / f"{i}.npz") as q:
        return [
            {k.split("_", 1)[1]: q[k] for k in q.files if k.startswith(f"{j}_")}
            for j in range(int(q["total"]))
        ]


def score(base, dest, ids):
    assert all((dest / f"{i}.npz").exists() for i in ids)
    manifest = json.loads(Path("orig_hashes.json").read_text())
    for i in ids:
        path = dest / f"label{i}.npz"
        if path.exists():
            continue
        t = None
        if i in TRAIN or case_group(i) in ("joint", "joint_dev", "other_VSD"):
            f = base / f"pat{i}_orig_seg.nii.gz"
            assert hashlib.sha256(f.read_bytes()).hexdigest() == manifest[f.name]
            t = get_target(base, i)
        rows = load(dest, i)
        metrics = np.full((len(rows), 3), np.nan)
        if t is not None:
            for j, row in enumerate(rows):
                for a, n in enumerate(["anchor", "local", "half"]):
                    loop = row["loop_" + n]
                    if len(loop):
                        metrics[j, a] = dist(t["loop"], loop)[0]
        np.savez(
            path, errors=metrics, radius=np.nan if t is None else np.median(t["r"])
        )
        print("Scored", i, flush=True)


if __name__ == "__main__":
    base, dest = map(Path, sys.argv[1:3])
    dest.mkdir(exist_ok=True)
    mode = sys.argv[3]
    if mode == "prepare":
        import time

        pending = set(range(3))
        while pending:
            for j in sorted(pending):
                p = Path("folds_cache") / f"fine_{j}.pt"
                if p.exists() and p.stat().st_size > 490000:
                    time.sleep(0.5)
                    predict(base, dest, split()[j], True)
                    pending.remove(j)
            if pending:
                time.sleep(2)
        score(base, dest, TRAIN)
    elif mode == "test":
        predict(base, dest, TEST, False)
    elif mode == "score_test":
        score(base, dest, TEST)
    elif mode == "train":
        predict(base, dest, TRAIN, True)
        score(base, dest, TRAIN)
    else:
        raise ValueError(mode)
