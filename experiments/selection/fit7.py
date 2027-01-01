from pathlib import Path
import numpy as np, sys, csv

sys.path.insert(0, "s4")
from model import BaffleGraph, torch, F
from train import calibrate
from train_edit import refs

torch.set_num_threads(1)
seeds = [27, 43, 71]


def training():
    rows = list(csv.DictReader(open("s4/source/S1_targets.csv")))
    d = np.load("s4/graph.npz")
    assert list(d["ids"]) == [r["study"] + "|" + r["design"] for r in rows]
    z = tuple(torch.from_numpy(d[k][: len(rows)]) for k in ["x", "mask", "V", "old"])
    y = torch.tensor([[float(r["A"]), float(r["B"])] for r in rows]).log()
    return rows, z, y


def train():
    Path("weights7").mkdir(exist_ok=True)
    g, z, y = training()
    r = refs(g)
    for mode in ["centered", "unlinked", "absolute"]:
        for seed in seeds:
            torch.manual_seed(seed)
            net = BaffleGraph()
            net.set_baseline(*calibrate(z[-1], y))
            opt = torch.optim.AdamW(net.parameters(), lr=0.005, weight_decay=0.01)
            for i in range(150):
                opt.zero_grad(set_to_none=True)
                p = net(*z, linked=mode != "unlinked")
                loss = F.huber_loss(p, y)
                if mode != "absolute":
                    loss = 0.25 * loss + F.huber_loss(p - p[r], y - y[r])
                loss.backward()
                opt.step()
            torch.save(net.state_dict(), f"weights7/{mode}_{seed}.pt")
            print(
                mode,
                seed,
                sum(p.numel() for p in net.parameters()),
                float(loss.detach()),
                flush=True,
            )


if __name__ == "__main__":
    train()
