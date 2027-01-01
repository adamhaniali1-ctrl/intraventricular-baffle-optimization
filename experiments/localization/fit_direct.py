import numpy as np, torch, sys, time
from torch.nn import functional as F
from pathlib import Path
from direct import Direct, MODES
from fetch_orig import TRAIN, TEST

SEEDS = (752, 953)


def fit(base, labels, maps, mode, seed, ids=TRAIN, prefix=""):
    torch.set_num_threads(3)
    torch.manual_seed(seed)
    assert set(ids) <= set(TRAIN) and not set(ids) & set(TEST)
    net = Direct(mode).to(memory_format=torch.channels_last_3d)
    X = []
    Y = []
    M = []
    S = []
    for i in ids:
        with np.load(base / f"{i}.npz") as f, np.load(
            labels / f"{i}.npz"
        ) as t, np.load(maps / f"{i}.npz") as m:
            X.append(f["x"])
            Y.append(f["y"])
            # A plane is a covector. Express its normal in scan-grid coordinates.
            T = m["T"][:3, :3]
            v = T.T @ t["n"] if t.files else np.array([1.0, 0.0, 0.0])
            M.append(v / np.linalg.norm(v))
            S.append(
                np.log(np.median(t["r"]) / np.cbrt(abs(np.linalg.det(T))) / 1.6)
                if t.files
                else 0.0
            )
    X = torch.tensor(np.stack(X))[:, None]
    Y = torch.tensor(np.stack(Y))
    M = torch.tensor(np.stack(M), dtype=torch.float32)
    S = torch.tensor(S, dtype=torch.float32)
    pos = torch.nonzero(Y[:, 3].amax((1, 2, 3)) > 0.1).flatten()
    assert len(pos) == 26 if len(ids) == 48 else len(pos) in (17, 18)
    opt = torch.optim.AdamW(net.parameters(), lr=0.004)
    steps = 720
    schedule = torch.optim.lr_scheduler.CosineAnnealingLR(opt, steps, eta_min=0.00025)
    start = time.time()
    for step in range(steps):
        ix = torch.randint(len(ids), (3,))
        ix[0] = pos[torch.randint(len(pos), (1,)).item()]
        a = torch.eye(3, 4).repeat(3, 1, 1)
        a[:, :, :3] += torch.randn(3, 3, 3) * 0.037
        a[:, :, 3] = (torch.rand(3, 3) * 2 - 1) * 0.125
        grid = F.affine_grid(a, X[ix].shape, align_corners=False)
        x = F.grid_sample(X[ix], grid, padding_mode="reflection", align_corners=False)
        y = F.grid_sample(Y[ix], grid, align_corners=False)
        z, field = net(
            (x + torch.randn_like(x) * 0.06).contiguous(
                memory_format=torch.channels_last_3d
            )
        )
        p = z.sigmoid()
        dims = (2, 3, 4)
        dice = (2 * (p * y).sum(dims) + 1) / ((p.square() + y.square()).sum(dims) + 1)
        valid = (y[:, 3].amax((1, 2, 3)) > 0.1).float()

        def mean(q):
            return (q * valid).sum() / valid.sum().clamp_min(1)

        base_loss = (
            1
            - (dice[:, :3].mean() * 3 + mean(dice[:, 3])) / 4
            + 0.5 * F.binary_cross_entropy_with_logits(z, y)
            + 0.07 * ((1 - valid) * p[:, 3].square().amax((1, 2, 3))).mean()
        )
        # Convert normalized affine_grid output->input matrix to array-index axes.
        d = torch.tensor(X.shape[2:], dtype=x.dtype)
        J = a[:, :, :3].flip((1, 2)) * d[:, None] / d[None, :]
        n = F.normalize(torch.einsum("bij,bi->bj", J, M[ix]), dim=1)
        nr = n[:, :, None] * n[:, None, :]
        tri = torch.triu_indices(3, 3)
        target = torch.cat(
            [
                nr[:, tri[0], tri[1]],
                (S[ix] - torch.linalg.det(J).abs().log() / 3)[:, None],
            ],
            1,
        )
        wt = F.avg_pool3d(y[:, 3:4], 2)
        wt = wt / wt.sum(dims, keepdim=True).clamp_min(1.0e-6)
        pred = (field * wt).sum(dims)
        geo = mean(
            (pred[:, :6] - target[:, :6]).square().mean(1)
            + 0.35 * F.smooth_l1_loss(pred[:, 6], target[:, 6], reduction="none")
        )
        loss = base_loss + 0.23 * geo
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(net.parameters(), 4.0)
        opt.step()
        schedule.step()
        if step % 120 == 0 or step == steps - 1:
            print(
                mode,
                seed,
                step,
                round(time.time() - start, 1),
                loss.item(),
                mean(dice[:, 3]).item(),
                flush=True,
            )
    torch.save(
        dict(weights=net.state_dict(), ids=ids, seed=seed, mode=mode),
        f"{prefix}{mode}_{seed}.pt",
    )


if __name__ == "__main__":
    for seed in SEEDS:
        fit(*map(Path, sys.argv[1:4]), sys.argv[4], seed)
