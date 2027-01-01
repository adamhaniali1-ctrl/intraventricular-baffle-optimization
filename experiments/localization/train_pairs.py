"""Two matched warm starts with a single difference in the loss."""

from pathlib import Path
import sys, time, numpy as np, torch
from torch.nn import functional as F
from fetch_orig import TRAIN, TEST
from locator import Locator


def agreement(p, axis, delta):
    a = [slice(None)] * 4
    b = a.copy()
    a[axis + 1] = slice(delta, None) if delta > 0 else slice(None, delta)
    b[axis + 1] = slice(None, -delta) if delta > 0 else slice(-delta, None)
    x = p[0, 2:][tuple(a)]
    y = p[1, 2:][tuple(b)]
    return (
        (x - y).square().sum((1, 2, 3)) / (1 + (x.square() + y.square()).sum((1, 2, 3)))
    ).mean()


def sample(x, y, j):
    sl = tuple(slice(int(d) + 16, int(d) + 64) for d in j)
    return x[sl], y[(slice(None),) + sl]


def normalize(x):
    x = np.clip(x, 0, np.percentile(x, 99.8))
    return (x - x.mean()) / max(x.std(), 1.0e-6)


def train(base, far, mode):
    torch.set_num_threads(3)
    torch.manual_seed(75012)
    rng = np.random.default_rng(75012)
    assert mode in ("paired_control", "paired_agree")
    state = torch.load("fine.pt", weights_only=True, map_location="cpu")
    assert set(state["ids"]) <= set(TRAIN) and not set(TRAIN) & set(TEST)
    model = Locator().to(memory_format=torch.channels_last_3d)
    model.load_state_dict(state["weights"])
    pos = []
    neg = []
    away = []
    for i in TRAIN:
        with np.load(base / f"{i}.npz") as q:
            (pos if q["positive"] else neg).append((q["x"], q["y"]))
        if (far / f"{i}.npy").is_file():
            away.extend(np.load(far / f"{i}.npy"))
    assert len(pos) == 26 and len(neg) == 22 and away
    print(len(pos), len(neg), len(away), flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=0.0008)
    steps = 480
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.00005)
    start = time.time()
    for s in range(steps):
        i = rng.integers(len(pos))
        a = rng.integers(-10, 11, size=3)
        axis = rng.integers(3)
        delta = rng.choice([-6, -4, 4, 6])
        b = a.copy()
        b[axis] += delta
        crops = [sample(*pos[i], j) for j in (a, b)]
        if s % 2:
            q = away[rng.integers(len(away))]
            crops.append((q[0], np.concatenate((q[1:], np.zeros_like(q[1:])))))
        else:
            crops.append(
                sample(*neg[rng.integers(len(neg))], rng.integers(-10, 11, size=3))
            )
        x = torch.from_numpy(np.stack([normalize(q[0]) for q in crops]).astype("f"))[
            :, None
        ]
        y = torch.from_numpy(np.stack([q[1] for q in crops]))
        z = model(
            (x + 0.04 * torch.randn_like(x)).contiguous(
                memory_format=torch.channels_last_3d
            )
        )
        p = z.sigmoid()
        dims = (2, 3, 4)
        dice = (2 * (p * y).sum(dims) + 1) / ((p.square() + y.square()).sum(dims) + 1)
        reg = agreement(p, axis, delta)
        loss = (
            1
            - 0.5 * (dice[:, :2].mean() + dice[:2, 2:].mean())
            + 0.5 * F.binary_cross_entropy_with_logits(z, y)
            + 0.1 * p[2, 2:].square().amax((1, 2, 3)).mean()
        )
        loss = loss + (0.25 if mode == "paired_agree" else 0.0) * reg
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 4.0)
        opt.step()
        sched.step()
        if s % 60 == 0 or s == steps - 1:
            print(s, round(time.time() - start, 1), loss.item(), reg.item(), flush=True)
    torch.save(
        dict(weights=model.state_dict(), ids=TRAIN, steps=steps, mode=mode),
        mode + ".pt",
    )


if __name__ == "__main__":
    train(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
