"""Direct full-scan chart prediction and matched neural interaction controls."""

import torch
from torch import nn
from torch.nn import functional as F
from locator import Locator, block

MODES = ("plain", "free", "opposed", "residual")


class Direct(Locator):
    def __init__(self, mode):
        super().__init__()
        assert mode in MODES
        self.mode = mode
        if mode == "residual":
            self.mid = nn.Identity()
            self.deep = nn.Identity()
            self.up = nn.Identity()
            self.local = nn.ModuleList(
                [
                    nn.Sequential(block(8, 8), block(8, 8), nn.GroupNorm(4, 8))
                    for _ in range(4)
                ]
            )
        if mode != "residual":
            self.local = self.local[:-1]
        self.anatomy = nn.Conv3d(8, 3, 1)
        self.head = nn.Sequential(nn.Conv3d(16, 12, 1), nn.SiLU(), nn.Conv3d(12, 8, 1))
        # Each pair learns two nonnegative, off-center spatial probes.
        self.filters = nn.Parameter(torch.randn(8, 27) * 0.40)
        self.register_buffer("center", torch.arange(27) == 13)

    def probes(self):
        w = self.filters.masked_fill(self.center, -1e4)
        a, b = w.chunk(2)
        if self.mode == "opposed":
            a = (a + b.flip(1)) * 0.5
            b = a.flip(1)
        return torch.cat([a, b]).softmax(1).reshape(8, 1, 3, 3, 3)

    def forward(self, x):
        a = self.low(x)

        def up(v, t):
            return F.interpolate(
                v, size=t.shape[2:], mode="trilinear", align_corners=False
            )

        if self.mode == "residual":
            h = a
            for layer in self.local:
                h = F.silu(h + layer(h))
        else:
            b = self.mid(a)
            c = self.deep(b)
            y = self.up(torch.cat([b, up(c, b)], 1))
            h = self.local(torch.cat([a, up(y, a)], 1))
        organ = self.anatomy(h)
        if self.mode in ("plain", "residual"):
            extra = h
        else:
            pair = F.conv3d(organ[:, 1:].sigmoid(), self.probes(), padding=1, groups=2)
            l, r = pair.chunk(2, 1)
            extra = torch.cat([4 * l * r, l - r], 1)
        out = self.head(torch.cat([h, extra], 1))
        maps = up(torch.cat([organ, out[:, :1]], 1), x)
        # Pool the chart separately for each possible site at the lower grid.
        return maps, out[:, 1:]
