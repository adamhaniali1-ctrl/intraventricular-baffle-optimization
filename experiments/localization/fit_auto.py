"""Fixed training recipes. The disjoint evaluation IDs cannot enter either fit."""

import numpy as np, torch, time, sys
from pathlib import Path
from torch.nn import functional as F
from locator import Locator
from fetch_orig import TRAIN, TEST


def fit(base, path, steps, ids, fine):
    torch.set_num_threads(3)
    torch.manual_seed(71643 + int(fine))
    assert not set(ids) & set(TEST) and all(i in TRAIN for i in ids)
    X = []
    Y = []
    for i in ids:
        with np.load(base / f"{i}.npz") as q:
            X.append(q["x"])
            Y.append(q["y"])
    X = torch.tensor(np.stack(X))[:, None]
    Y = torch.tensor(np.stack(Y))
    model = Locator().to(memory_format=torch.channels_last_3d)
    opt = torch.optim.AdamW(model.parameters(), lr=0.004)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.00025)
    t = time.time()
    pos = torch.nonzero(Y[:, 3].amax((1, 2, 3)) > 0.1).flatten()
    print("positive training contacts", len(pos), "of", len(ids), flush=True)
    for s in range(steps):
        ix = torch.randint(len(ids), (3,))
        ix[0] = pos[torch.randint(len(pos), (1,)).item()]
        a = torch.eye(3, 4).repeat(3, 1, 1)
        rand = torch.randn(3, 3, 3)
        a[:, :, :3] += rand * (0.11 if fine else 0.037)
        if fine:
            a[:, :, :3] += torch.eye(3)[None] * torch.randn(3, 1, 1) * 0.095
        a[:, :, 3] = (torch.rand(3, 3) * 2 - 1) * (0.44 if fine else 0.125)
        grid = F.affine_grid(a, X[ix].shape, align_corners=False)
        x = F.grid_sample(X[ix], grid, padding_mode="reflection", align_corners=False)
        y = F.grid_sample(Y[ix], grid, align_corners=False)
        x = x + torch.randn_like(x) * 0.06
        z = model(x.contiguous(memory_format=torch.channels_last_3d))
        p = z.sigmoid()
        A = (2 * (p * y).sum((2, 3, 4)) + 1) / (
            (p.square() + y.square()).sum((2, 3, 4)) + 1
        )
        scores = torch.cat(
            [
                A[:, :3].mean(0),
                (
                    (A[:, 3] * y[:, 3].amax((1, 2, 3))).sum()
                    / (y[:, 3].amax((1, 2, 3)).sum() + 1e-5)
                ).view(1),
            ]
        )
        loss = (1 - scores).mean() + 0.5 * F.binary_cross_entropy_with_logits(z, y)
        if not fine:
            # Discourage spurious peaks on training examples without a labeled contact.
            negative = (y[:, 3].amax((1, 2, 3)) < 0.1).float()
            loss = loss + 0.07 * (negative * p[:, 3].square().amax((1, 2, 3))).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 4.0)
        opt.step()
        sched.step()
        if s % 60 == 0 or s == steps - 1:
            print(
                s,
                round(time.time() - t, 2),
                scores.detach().numpy().round(3),
                flush=True,
            )
    torch.save({"weights": model.state_dict(), "ids": ids, "steps": steps}, path)


if __name__ == "__main__":
    base = Path(sys.argv[1])
    ids = sorted(int(p.stem) for p in base.glob("*.npz"))
    fine = sys.argv[2] == "fine"
    if "--pilot" in sys.argv:
        fit(base, "temp_" + sys.argv[2] + ".pt", 250, ids, fine)
    else:
        assert sorted(ids + [int(p.stem) for p in base.glob("*.skip")]) == TRAIN
        fit(base, sys.argv[2] + ".pt", 850 if fine else 720, ids, fine)
