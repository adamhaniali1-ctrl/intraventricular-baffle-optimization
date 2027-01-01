"""Shared feature extractor and a signed map from the reference to each design."""

from neural import *

VARIANTS = ["centered", "edit", "edit_shift", "edit_cost"]


def transport_delta(V, V0, Fmaps, F0, mode):
    # Changes at paired intersections. Positive A gain consumes B space locally.
    d = (V - V0) / 1.5
    if mode == "edit_shift":
        d = d.roll((14, 14), (-2, -1))
    if mode == "edit_cost":
        emphasis = (Fmaps[:, 2:] + F0[:, 2:]) / 2
        W = emphasis / emphasis.sum((2, 3), keepdim=True).clamp_min(1e-9)
        return (
            torch.stack([d, -d.transpose(1, 2)], 1)
            * torch.stack([W[:, 0], W[:, 1].transpose(1, 2)], 1)
            * 784.0
        )
    return torch.stack([d, -d.transpose(1, 2)], 1)


class PatchEdit(TestGraph):
    def __init__(self, width=16):
        super().__init__(width)
        self.project = torch.nn.Linear(width, width, bias=False)

    def forward(self, x, live, V, proxy, maps, mode, ref):
        mask = live[..., None]
        h = F.silu(self.stem(x)) * mask
        for layer in self.along[:2]:
            h = layer(h, mask)
        ab, ba = coupling(V)
        peer = torch.stack([ab @ h[:, 1], ba @ h[:, 0]], dim=1)
        mixed = (
            h + torch.sigmoid(self.gate(torch.cat([h, peer], -1))) * self.bridge(peer)
        ) * mask
        h = self.along[2](mixed, mask)
        if mode != "centered":
            # Symmetric state times antisymmetric volume changes. No tile-to-tile flow.
            delta = transport_delta(V, V[ref], maps, maps[ref], mode)
            context = (h + h[ref]) * 0.5
            change = self.project(delta @ context.flip(1) / 28.0)
            h = h + change
        out = self.squeeze(h) * mask
        bands = out.reshape(len(x), 2, 7, 4, 4).mean(3).flatten(2)
        residual = torch.cat([m(bands[:, i]) for i, m in enumerate(self.heads)], -1)
        return self.offset + self.slope * proxy + residual
