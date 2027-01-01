"""Equal subject weighting. Leave-one-subject-out evaluation within held-out base folds."""

import sys, csv, torch, numpy as np
from torch.nn import functional as F
from pathlib import Path
from build_selection import load, folds
from fetch_orig import TRAIN, TEST
from judge import Judge, tensors, MODES, scores

torch.set_num_threads(1)


def dataset(folder):
    data = {}
    for i in TRAIN:
        r = load(folder, i)
        with np.load(folder / f"label{i}.npz") as q:
            for j, x in enumerate(r):
                x["errors"] = q["errors"][j, :2]
                x["radius"] = float(q["radius"])
                x["id"] = i
        data[i] = r
    return data


def fit(data, ids, mode):
    assert set(ids) <= set(TRAIN) and set(ids).isdisjoint(TEST)
    rows = []
    weights = []
    for i in ids:
        active = [r for r in data[i] if r["valid"].any()]
        rows.extend(active)
        if active:
            weights.extend([1.0 / len(active)] * len(active))
    assert len(rows) > 0
    m, a, w, v = tensors(rows)
    sw = torch.tensor(weights, dtype=torch.float32)
    er = torch.tensor(np.stack([r["errors"] for r in rows]), dtype=torch.float32)
    scale = torch.tensor([r["radius"] for r in rows], dtype=torch.float32)
    # No labelled contact is a weak zero-quality training example, never a medical diagnosis.
    target = torch.exp(-torch.nan_to_num(er / scale[:, None], nan=100.0))
    pair = v.prod(1) * torch.isfinite(scale).float()
    rank = torch.sigmoid(4 * torch.nan_to_num((er[:, 1] - er[:, 0]) / scale, nan=0.0))
    torch.manual_seed(22631)
    net = Judge(mode)
    with torch.no_grad():
        weights = sw[:, None] * v / v.sum(1, keepdim=True).clamp_min(1)
        weights = weights / weights.sum()

        def moments(x, z):
            z = z[..., None]
            axes = tuple(range(x.ndim - 1))
            mu = (x * z).sum(axes)
            sd = (((x - mu).square() * z).sum(axes)).sqrt()
            return mu, sd.clamp_min(0.05)

        u, b = moments(m, weights)
        t, k = moments(a, weights[..., None] / 64)
        net.mu.copy_(torch.cat([u, t]))
        net.sd.copy_(torch.cat([b, k]))
    opt = torch.optim.Adam(net.parameters(), lr=0.035)
    for step in range(130):
        z = net(m, a, w)
        loss = (
            F.binary_cross_entropy_with_logits(z, target, reduction="none") * weights
        ).sum()
        if mode != "absolute":
            comp = F.binary_cross_entropy_with_logits(
                3 * (z[:, 0] - z[:, 1]), rank, reduction="none"
            )
            loss = loss + 0.22 * (comp * pair * sw).sum() / (pair * sw).sum().clamp_min(
                1
            )
        reg = (
            net.head.weight.square().sum()
            + net.sector.weight.square().sum()
            + net.sector.bias.square().sum()
        )
        loss = loss + 0.018 * reg
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert torch.isfinite(loss)
    return net.eval()


def run(folder):
    data = dataset(folder)
    test = [load(folder, i)[0] for i in TEST]
    with open("judge_scores.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id split fold method anchor_score local_score".split())
        for mode in MODES:
            net = fit(data, TRAIN, mode)
            if mode == "select":
                torch.save(
                    dict(mode=mode, weights=net.state_dict(), ids=TRAIN), "selector.pt"
                )
            for i, s in zip(TEST, scores(net, test)):
                w.writerow([i, "evaluation", -1, mode, *s])
            for i in TRAIN:
                ids = [j for j in TRAIN if j != i and folds[j] == folds[i]]
                assert len(ids) == 15 and i not in ids
                inner = fit(data, ids, mode)
                s = scores(inner, [data[i][0]])[0]
                w.writerow([i, "development", folds[i], mode, *s])
            print("Scored", mode, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
