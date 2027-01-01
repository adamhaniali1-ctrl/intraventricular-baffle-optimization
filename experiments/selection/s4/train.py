import csv, sys, os, time
import numpy as np
from pathlib import Path
import torch
from neural import TestGraph, MODES
from concurrent.futures import ProcessPoolExecutor

seeds = (27, 43, 71)
studies = ["000", "025", "035"]


def data():
    with np.load("graph.npz") as d:
        with open("source/S1_targets.csv") as f:
            g = list(csv.DictReader(f))
        assert list(d["ids"]) == [r["study"] + "|" + r["design"] for r in g]
        Z = tuple(torch.from_numpy(d[k]) for k in ["x", "mask", "V", "old", "F"])
    y = torch.tensor([[float(r["A"]), float(r["B"])] for r in g]).log()
    return g, Z, y


def calibrate(p, y):
    b = ((p - p.mean(0)) * (y - y.mean(0))).sum(0) / (p - p.mean(0)).square().sum(0)
    return b, y.mean(0) - p.mean(0) * b


def job(args):
    mode, k, seed = args
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    g, Z, y = data()
    it = np.array([a["study"] != k for a in g])
    train = tuple(a[: len(g)][it] for a in Z)
    tgt = y[it]
    net = TestGraph()
    net.set_baseline(*calibrate(train[3], tgt))
    opt = torch.optim.AdamW(net.parameters(), lr=0.005, weight_decay=0.01)
    for step in range(150):
        opt.zero_grad(set_to_none=True)
        pred = net(*train, mode)
        loss = torch.nn.functional.huber_loss(pred, tgt, delta=1.0)
        if mode.startswith("relative"):
            # Equal-sized training groups. Centered error equals half mean
            # squared log-ratio error across ordered pairs in that chamber.
            diff = (pred - tgt).reshape(2, 34, 2)
            loss = loss + (diff - diff.mean(1, keepdims=True)).square().mean()
        loss.backward()
        opt.step()
    # Outputs ordered by held-out design. Include alternate walls only for sensitivity.
    with torch.no_grad():
        pred = net(*(a[np.tile(~it, 2)] for a in Z), mode).numpy()
    assert pred.shape == (68, 2) and np.isfinite(pred).all()
    np.save(f"pred/{mode}_{k}_{seed}.npy", pred)
    if mode == "stage3":
        # Only the active Stage 3 graph is needed for both finalist checkpoints.
        from model import BaffleGraph

        model = BaffleGraph()
        model.load_state_dict(
            {key: v for key, v in net.state_dict().items() if key in model.state_dict()}
        )
        with torch.no_grad():
            pr = model(*(a[np.tile(~it, 2)] for a in Z[:4])).numpy()
        np.testing.assert_allclose(pr, pred, atol=1e-6)
        Path("weights").mkdir(exist_ok=True)
        torch.save(model.state_dict(), f"weights/{mode}_{k}_{seed}.pt")
    return args


if __name__ == "__main__":
    Path("pred").mkdir(exist_ok=True)
    modes = sys.argv[1:] or MODES
    jobs = [(m, k, seed) for m in modes for k in studies for seed in seeds]
    start = time.time()
    with ProcessPoolExecutor(3) as ex:
        for arg in ex.map(job, jobs):
            print(arg, round(time.time() - start, 2), flush=True)
