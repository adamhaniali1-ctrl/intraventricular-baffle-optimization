"""Paired-plane scorer. An experiment on the source of boundary evidence."""

import torch, math
from torch import nn
from torch.nn import functional as F
from ring import nll

MODES = ["center", "stack", "straight", "broken", "paired"]


def paths(x, mode):
    """r + z*s sampled without radial wrap. The broken control reverses the
    outer offsets, preserving the sampled locations across the slope bank."""
    assert mode in ("paired", "straight", "broken", "share")
    g, far_l, near_l, c, near_r, far_r = x.unbind(-1)

    def sample(v, offset):
        if offset == 0:
            return v
        p = F.pad(v, (4, 4), mode="replicate")
        return p[..., 4 + offset : 4 + offset + v.shape[-1]]

    bank = []
    for s in ((0,) if mode == "straight" else (-2, -1, 0, 1, 2)):
        t = 2 * s if mode != "broken" else -2 * s
        l, r = sample(near_l, -s), sample(near_r, s)
        a, b = sample(far_l, -t), sample(far_r, t)
        bank.append(
            torch.stack(
                [g, c, (l + r) * 0.5, (l - r).abs(), (a + b) * 0.5, (a - b).abs()], -1
            )
        )
    return torch.stack(bank, -2)


class Rim(nn.Module):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        if mode == "center":
            self.score = nn.Sequential(
                nn.Linear(2, 8), nn.SiLU(), nn.Linear(8, 1, bias=False)
            )
        elif mode == "stack":
            # Sees all 5 profiles over the full 9-bin radial field and rough geometry.
            self.score = nn.Sequential(
                nn.Conv1d(6, 16, 9, padding=4, padding_mode="replicate"),
                nn.SiLU(),
                nn.Conv1d(16, 8, 1),
                nn.SiLU(),
                nn.Conv1d(8, 1, 1, bias=False),
            )
        elif mode in ("paired", "straight", "broken", "share"):
            self.score = nn.Sequential(
                nn.Linear(6, 16),
                nn.SiLU(),
                nn.Linear(16, 8),
                nn.SiLU(),
                nn.Linear(8, 1, bias=False),
            )
        else:
            raise ValueError(mode)
        if mode == "share":
            self.strength = nn.Parameter(torch.tensor(-0.5))
        self.raw = nn.Parameter(torch.tensor(-0.8))

    def forward(self, x):
        if self.mode == "center":
            u = self.score(x[..., [0, 3]]).squeeze(-1)
        elif self.mode == "stack":
            b, n, k, _ = x.shape
            u = self.score(x.reshape(b * n, k, 6).transpose(1, 2)).reshape(b, n, k)
        else:
            values = self.score(paths(x, self.mode)).squeeze(-1)
            if self.mode == "share":
                # Collapse radius first. Borrow only the tilt estimate from nearby
                # spokes; the center does not vote on its own prior.
                votes = torch.logsumexp(values, dim=2)
                around = sum(votes.roll(i, 1) for i in (-2, -1, 1, 2)) / 4
                prior = F.log_softmax(F.softplus(self.strength) * around, dim=-1)
                u = torch.logsumexp(values + prior.unsqueeze(2), -1)
            else:
                u = torch.logsumexp(values, -1) - math.log(values.shape[-1])
        return u, F.softplus(self.raw) + 0.001

    def loss(self, x, y):
        return nll(*self(x), y)
