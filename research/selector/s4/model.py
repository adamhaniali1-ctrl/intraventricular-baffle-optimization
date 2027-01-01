"""Untrained Stage 3 reference network. Input contract in geometry.py."""

import torch
from torch import nn
from torch.nn import functional as F


def coupling(V):
    # Rows of V follow the tunnel. Columns follow the pulmonary passage.
    # The factor on B is the proportion of the full strip occupied by A.
    return V / V.sum(-1, keepdim=True).clamp_min(1.0e-12), V.transpose(1, 2) / 42.0


class AlongRoute(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.mix = nn.Linear(3 * width, width)

    def forward(self, h, mask):
        # Independent weights on predecessor, self and successor. No wrapping.
        pad = F.pad(h, (0, 0, 1, 1))
        window = torch.cat([pad[:, :, :-2], h, pad[:, :, 2:]], dim=-1)
        return mask * (h + F.silu(self.mix(window)))


class BaffleGraph(nn.Module):
    def __init__(self, width=16):
        super().__init__()
        self.stem = nn.Linear(18, width)
        self.along = nn.ModuleList([AlongRoute(width) for i in range(3)])
        self.bridge = nn.Linear(width, width, bias=False)
        self.gate = nn.Linear(2 * width, width)
        self.squeeze = nn.Linear(width, 4)
        self.heads = nn.ModuleList(
            [
                nn.Sequential(nn.Linear(28, 8), nn.SiLU(), nn.Linear(8, 1))
                for i in range(2)
            ]
        )
        # Stage 3 plumbing uses unit slope and zero intercept. These are NOT fitted.
        self.register_buffer("slope", torch.ones(2))
        self.register_buffer("offset", torch.zeros(2))
        self.register_buffer("calibrated", torch.tensor(False))

    @torch.no_grad()
    def set_baseline(self, slope, offset):
        """Load frozen, training-only log-linear coefficients."""
        slope = torch.as_tensor(slope).to(self.slope)
        offset = torch.as_tensor(offset).to(self.offset)
        if (
            slope.shape != (2,)
            or offset.shape != (2,)
            or not torch.isfinite(slope + offset).all()
        ):
            raise ValueError("invalid calibration")
        self.slope.copy_(slope)
        self.offset.copy_(offset)
        self.calibrated.fill_(True)

    def forward(self, x, live, V, proxy, *, linked=True, debug=False):
        if not debug and not bool(self.calibrated):
            raise RuntimeError(
                "No fitted baseline. Use debug=True only for structural checks."
            )
        mask = live[..., None]
        h = F.silu(self.stem(x)) * mask
        h = self.along[0](h, mask)
        h = self.along[1](h, mask)
        if linked:
            ab, ba = coupling(V)
            # One simultaneous exchange of geometry features only.
            peer = torch.stack([ab @ h[:, 1], ba @ h[:, 0]], dim=1)
            gate = torch.sigmoid(self.gate(torch.cat([h, peer], -1)))
            h = (h + gate * self.bridge(peer)) * mask
        h = self.along[2](h, mask)
        out = self.squeeze(h) * mask
        # Keep positions 0..6 distinct. Empty sections contribute zero.
        bands = out.reshape(len(x), 2, 7, 4, 4).mean(3).flatten(2)
        residual = torch.cat(
            [layer(bands[:, i]) for i, layer in enumerate(self.heads)], -1
        )
        return self.offset + self.slope * proxy + residual
