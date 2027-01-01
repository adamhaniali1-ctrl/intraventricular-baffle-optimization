"""Alternative scorer retaining which side is consistent while remaining reversible."""

import torch, math
from torch import nn
from torch.nn import functional as F
from model import Rim


def shift(v, offset):
    # Scalar radial shift in bins, linear interpolation, edge replication.
    i = math.floor(offset)
    f = offset - i

    def take(j):
        if j == 0:
            return v
        return v.index_select(
            -1,
            (torch.arange(v.shape[-1], device=v.device) + j).clamp(0, v.shape[-1] - 1),
        )

    return take(i) if f == 0 else take(i) * (1 - f) + take(i + 1) * f


def bank(x, step=1.0, link=True, curves=(0.0,)):
    # Positions and radii expressed relative to a reference step.
    if step <= 0:
        raise ValueError("Positive step required")
    g, far_l, near_l, c, near_r, far_r = x.unbind(-1)
    out = []
    for q in curves:
        for s in (-2, -1, 0, 1, 2):

            def at(v, z):
                t = z * step
                return shift(v, s * t + q * t * t)

            l, r, a, b = at(near_l, -1), at(near_r, 1), at(far_l, -2), at(far_r, 2)
            d, e = l - r, a - b
            f = [g, c, (l + r) / 2, d.abs(), (a + b) / 2, e.abs()]
            if link:
                f.append(d * e)
            out.append(torch.stack(f, -1))
    return torch.stack(out, -2)


class Linked(Rim):
    def __init__(self, mode="link"):
        super().__init__("paired")
        self.score[0] = nn.Linear(7, 16)

    def forward(self, x):
        return aggregate(self, x), F.softplus(self.raw) + 0.001


def aggregate(net, x, step=1.0, curves=(0.0,), zero=False):
    features = bank(x, step, isinstance(net, Linked), curves)
    if zero:
        features[..., 6] = 0
    scores = net.score(features).squeeze(-1)
    return torch.logsumexp(scores, dim=-1) - math.log(scores.shape[-1])


if __name__ == "__main__":
    import train

    train.Rim = Linked
    train.main(["link"], "link_fit.csv")
