"""One shared clearance edit gives both route sensitivities. Inputs in signals.py."""

from model import BaffleGraph, coupling, F, torch

MODES = [
    "stage3",
    "separate",
    "links",
    "pool",
    "both",
    "shift",
    "local",
    "placebo",
    "relative",
    "relative_pool",
    "relative_both",
    "relative_placebo",
]


def transfer(maps):
    A, B = maps[:, 2], maps[:, 3]
    # Same physical tile, two different derivative magnitudes. Dot overlap is
    # bounded by one after normalizing each side over its own receiving strip.
    overlap = torch.sqrt(A * B)
    a = (
        overlap
        / A.sum(-1, keepdim=True).clamp_min(1.0e-10).sqrt()
        / B.sum(-1, keepdim=True).clamp_min(1.0e-10).sqrt()
    )
    b = (
        overlap
        / B.sum(-2, keepdim=True).clamp_min(1.0e-10).sqrt()
        / A.sum(-2, keepdim=True).clamp_min(1.0e-10).sqrt()
    )
    return a, b.transpose(1, 2)


class TestGraph(BaffleGraph):
    def forward(self, x, live, V, proxy, maps, mode):
        if not bool(self.calibrated):
            raise ValueError("fit on train cases only")
        assert mode in MODES
        mask = live[..., None]
        h = F.silu(self.stem(x)) * mask
        for layer in self.along[:2]:
            h = layer(h, mask)
        if mode not in (
            "separate",
            "local",
            "placebo",
            "relative",
            "relative_pool",
            "relative_placebo",
        ):
            ab, ba = (
                transfer(maps)
                if mode in ("links", "both", "shift", "relative_both")
                else coupling(V)
            )
            if mode == "shift":
                ab, ba = ab.roll(14, -1), ba.roll(14, -1)
            peer = torch.stack([ab @ h[:, 1], ba @ h[:, 0]], dim=1)
            h = (
                h
                + torch.sigmoid(self.gate(torch.cat([h, peer], -1))) * self.bridge(peer)
            ) * mask
        h = self.along[2](h, mask)
        out = self.squeeze(h) * mask
        if mode in (
            "pool",
            "both",
            "shift",
            "local",
            "placebo",
            "relative_pool",
            "relative_both",
            "relative_placebo",
        ):
            weight = torch.stack([maps[:, 2].sum(2), maps[:, 3].sum(1)], dim=1)
            # Half ordinary ordered readout. Half proportional to change in log R.
            weight = weight / weight.sum(-1, keepdim=True).clamp_min(1.0e-10)
            if mode in ("placebo", "relative_placebo"):
                weight = weight.roll(14, -1)
            out = out * (0.5 + 14 * weight[..., None])
        bands = out.reshape(len(x), 2, 7, 4, 4).mean(3).flatten(2)
        res = torch.cat([m(bands[:, i]) for i, m in enumerate(self.heads)], -1)
        return self.offset + self.slope * proxy + res
