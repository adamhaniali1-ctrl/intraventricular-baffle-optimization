import torch, csv, numpy as np, time
from pathlib import Path
from model import Rim, MODES
from phantom import group, tensor
from ring import decode

torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)
SEEDS = [12, 37, 89]
ROOT = Path(__file__).resolve().parent / "runs"


def load(mode, seed):
    net = Rim(mode)
    net.load_state_dict(
        torch.load(ROOT / f"{mode}_{seed}.pt", map_location="cpu", weights_only=True)
    )
    return net.eval()


def main(modes=MODES, log="fit.csv"):
    ROOT.mkdir(exist_ok=True)
    x, y = tensor(group(480, 50101, "mix"))
    vx, vy = tensor(group(120, 51101, "mix"))
    start = time.time()
    with open(ROOT / log, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "seed", "epoch", "train_nll", "val_nll"])
        for seed in SEEDS:
            for mode in modes:
                torch.manual_seed(seed)
                net = Rim(mode)
                opt = torch.optim.AdamW(net.parameters(), lr=0.016, weight_decay=0.001)
                best = float("inf")
                for epoch in range(10):
                    if epoch == 7:
                        opt.param_groups[0]["lr"] = 0.005
                    total = 0.0
                    for i in torch.randperm(len(x)).split(16):
                        opt.zero_grad()
                        loss = net.loss(x[i], y[i])
                        loss.backward()
                        torch.nn.utils.clip_grad_norm_(
                            net.parameters(), 5.0, error_if_nonfinite=True
                        )
                        opt.step()
                        total += loss.item() * len(i)
                    with torch.no_grad():
                        val = sum(
                            net.loss(vx[j], vy[j]).item() * len(j)
                            for j in torch.arange(len(vx)).split(16)
                        ) / len(vx)
                    w.writerow([mode, seed, epoch + 1, total / len(x), val])
                    f.flush()
                    if val < best:
                        best = val
                        torch.save(net.state_dict(), ROOT / f"{mode}_{seed}.pt")
                print(
                    mode,
                    seed,
                    round(best, 4),
                    round(time.time() - start, 1),
                    flush=True,
                )
    print("FINISHED")


if __name__ == "__main__":
    main()
