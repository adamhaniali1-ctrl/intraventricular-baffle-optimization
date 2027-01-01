"""Coarse whole-volume heart, ventricular and contact localization network."""

import torch
from torch import nn
from torch.nn import functional as F


def block(a, b, stride=1):
    return nn.Sequential(
        nn.Conv3d(a, b, 3, stride=stride, padding=1, bias=False),
        nn.GroupNorm(4, b),
        nn.SiLU(),
    )


class Locator(nn.Module):
    def __init__(self):
        super().__init__()
        self.low = nn.Sequential(block(1, 8, 2), block(8, 8))
        self.mid = nn.Sequential(block(8, 16, 2), block(16, 16))
        self.deep = nn.Sequential(block(16, 32, 2), block(32, 32), block(32, 32))
        self.up = nn.Sequential(block(48, 16), block(16, 16))
        self.local = nn.Sequential(block(24, 12), block(12, 8), nn.Conv3d(8, 4, 1))

    def forward(self, x):
        a = self.low(x)
        b = self.mid(a)
        c = self.deep(b)

        def fuse(x, y):
            return torch.cat(
                (
                    x,
                    F.interpolate(
                        y, size=x.shape[2:], mode="trilinear", align_corners=False
                    ),
                ),
                1,
            )

        u = self.up(fuse(b, c))
        return F.interpolate(
            self.local(fuse(a, u)),
            scale_factor=2,
            mode="trilinear",
            align_corners=False,
        )
