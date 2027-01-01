"""Experimental VSD-RimNet design. No trained weights or clinical predictions.
Input axes are (batch=1, 1, X, Y, Z). Coordinates are RAS millimetres.
"""

import math, torch
from torch import nn
from torch.nn import functional as F


def block(c, d, stride=1, dilation=(1, 1)):
    return nn.Sequential(
        nn.Conv3d(c, d, 3, stride, dilation[0], dilation=dilation[0], bias=False),
        nn.GroupNorm(8, d),
        nn.SiLU(),
        nn.Conv3d(d, d, 3, padding=dilation[1], dilation=dilation[1], bias=False),
        nn.GroupNorm(8, d),
        nn.SiLU(),
    )


def axes(n):
    a = torch.arange(n) * 2 * math.pi / n
    return torch.stack([torch.cos(a), torch.sin(a)], -1)


def cube(n, s):
    x = torch.linspace(-s, s, n)
    return torch.stack(torch.meshgrid(x, x, x, indexing="ij"), -1)


def sample(volume, points, affine):
    # Sample physical coordinates in an arbitrary rectangular grid.
    v = (points - affine[:3, 3]) @ torch.linalg.inv(affine[:3, :3]).T
    grid = 2 * v / (v.new_tensor(volume.shape[-3:]) - 1) - 1
    ok = (grid.abs() <= 1.00001).all(-1)
    g = grid.flip(-1).reshape(1, 1, 1, -1, 3)
    values = F.grid_sample(volume, g, align_corners=True, padding_mode="zeros")
    return values.reshape(volume.size(1), *points.shape[:-1]).movedim(0, -1), ok


def basis(n):
    n = F.normalize(n, dim=-1)
    u = F.one_hot(n.abs().argmin(-1), 3).to(n)
    u = F.normalize(u - (u * n).sum(-1, True) * n, dim=-1)
    return torch.stack([u, torch.linalg.cross(n, u), n], 1)


def blind_input(x, g):
    # x contains only native intensity and a field-of-view flag.
    mask = (torch.linalg.vector_norm(g[..., :2], dim=-1) < 1.25).to(x)
    return torch.cat([x * (1 - mask), mask.expand(len(x), 1, *mask.shape)], 1)


def reach(p, src, dst, steps=12):
    # Strongest product path of at most 'steps' six-neighbor moves.
    y = src * p
    for _ in range(steps):
        a = F.max_pool3d(y, (3, 1, 1), 1, (1, 0, 0))
        b = F.max_pool3d(y, (1, 3, 1), 1, (0, 1, 0))
        c = F.max_pool3d(y, (1, 1, 3), 1, (0, 0, 1))
        y = torch.maximum(y, p * torch.maximum(a, torch.maximum(b, c)))
    return (y * dst).flatten(1).amax(1)


def intervention(p, lv, rv, g):
    # All interventions share a fixed route field and fixed terminal sets.
    x, y, z = g.unbind(-1)

    def disk(dx):
        return (((x - dx) ** 2 + y**2 <= 1.0) & (z.abs() < 0.01)).to(p)

    src = lv * (z >= 0.74)
    dst = rv * (z <= -0.74)

    def cut(mask):
        return reach(p * (1 - mask), src, dst)

    base = cut(0.0)
    loss = base - cut(disk(0.0))
    sham = base - 0.5 * (cut(disk(-1.25)) + cut(disk(1.25)))
    return torch.stack([base, loss, sham, loss - sham], 1)


class Encoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.down = nn.ModuleList(
            [block(a, b, 2) for a, b in [(1, 32), (32, 64), (64, 128), (128, 320)]]
        )
        self.pos = nn.Parameter(0.01 * torch.randn(1, 216, 320))
        self.att = nn.ModuleList(
            [
                nn.TransformerEncoderLayer(
                    320,
                    8,
                    1280,
                    dropout=0.0,
                    activation="gelu",
                    batch_first=True,
                    norm_first=True,
                )
                for _ in range(5)
            ]
        )
        self.up = nn.ModuleList([block(448, 128), block(192, 64), block(96, 32)])
        self.output = nn.Conv3d(32, 9, 1)
        self.null = nn.Linear(320, 1)

    def forward(self, v):
        t = F.interpolate(v, size=(96,) * 3, mode="trilinear", align_corners=True)
        skip = []
        for layer in self.down:
            t = layer(t)
            skip.append(t)
        tok = t.flatten(2).transpose(1, 2) + self.pos
        for layer in self.att:
            tok = layer(tok)
        t = tok.transpose(1, 2).reshape_as(t)
        for layer, h in zip(self.up, skip[-2::-1]):
            t = layer(
                torch.cat(
                    [
                        F.interpolate(
                            t, size=h.shape[2:], mode="trilinear", align_corners=True
                        ),
                        h,
                    ],
                    1,
                )
            )
        return self.output(t), self.null(tok.mean(1)).reshape(1)


def proposals(raw, V, A, k):
    heat = raw[0, 0]
    h = heat.detach().clone()
    ids = []
    shape = heat.new_tensor(heat.shape)
    # Maxima on 48-cube, suppress a 7-cube around each. No label-based cropping.
    for _ in range(k):
        ix = torch.stack(torch.unravel_index(h.argmax(), h.shape))
        ids.append(ix)
        h[tuple(slice(max(0, j - 3), j + 4) for j in ix.tolist())] = -torch.inf
    ids = torch.stack(ids)
    vals = raw[0].movedim(0, -1)[tuple(ids.T)]
    coord = (ids + 0.5 * vals[:, 1:4].tanh()) / (shape - 1)
    c = coord * (heat.new_tensor(V.shape[-3:]) - 1) @ A[:3, :3].T + A[:3, 3]
    n = vals[:, 4:7]
    n = torch.where(
        n.norm(dim=-1, keepdim=True) > 1e-5, n, n.new_tensor([0.0, 0.0, 1.0])
    )
    radius = 2 + 18 * vals[:, 7].sigmoid()
    return c, basis(n), radius, vals[:, 0], vals[:, 8]


def plane_fit(uv, z, weight):
    # Fixed initial plane coordinates. Remove global modes from the residual.
    X = torch.cat([torch.ones_like(z)[..., None], uv], -1)
    eye = torch.eye(3, device=z.device, dtype=z.dtype)

    def fit(w, y):
        xt = X.transpose(1, 2) * w[:, None]
        return torch.linalg.solve(xt @ X + 1e-5 * eye, xt @ y[..., None]).squeeze(-1)

    w = weight
    for _ in range(3):
        beta = fit(w, z)
        diff = z - (X * beta[:, None]).sum(-1)
        w = weight / (1 + (diff / 0.15).square())
    h = diff * weight
    for _ in range(3):
        h = (h.roll(1, 1) + 2 * h + h.roll(-1, 1)) / 4
    h = h - (X * fit(torch.ones_like(weight), h)[:, None]).sum(-1)
    h = h / (1 + h.abs().amax(1, keepdim=True) / 0.5)
    return beta, h


def cyclic(radius, weight):
    n = radius.shape[-1]
    D = torch.eye(n, dtype=radius.dtype, device=radius.device)
    D = D - D.roll(1, 1)
    return torch.linalg.solve(
        torch.diag_embed(weight) + 0.25 * D.T @ D, (weight * radius)[..., None]
    ).squeeze(-1)


class Rim(nn.Module):
    def __init__(self):
        super().__init__()
        self.register_buffer("uv", axes(64))
        self.register_buffer("rho", torch.linspace(0.25, 1.85, 32))
        self.register_buffer("height", torch.linspace(-0.75, 0.75, 17))
        self.voter = nn.Sequential(
            nn.Conv2d(4, 16, 3, padding=1),
            nn.SiLU(),
            nn.Conv2d(16, 16, 3, padding=1),
            nn.SiLU(),
            nn.Conv2d(16, 1, 1),
        )
        self.policy = nn.Sequential(nn.Linear(6, 16), nn.SiLU(), nn.Linear(16, 3))
        self.scorer = nn.Sequential(nn.Linear(8, 24), nn.SiLU(), nn.Linear(24, 1))

    def forward(self, V, A, c, B, R, local, curvature=True, adaptive=True):
        k = len(c)

        # Each chart has its own physical scale and orthonormal axes.
        def world(q):
            return c[:, None, None, None, :] + R[
                :, None, None, None, None
            ] * torch.einsum("kajzi,kih->kajzh", q, B)

        xy = self.uv[:, None, :] * self.rho[None, :, None]
        uv = xy[None, :, :, None, :].expand(k, 64, 32, 17, 2)
        z = self.height[None, None, None, :, None].expand(k, 64, 32, 17, 1)
        q = torch.cat([uv, z], -1)
        im, valid = sample(V, world(q), A)
        # The local lattice covers [-2.25,2.25] on each chart axis.
        maps = F.grid_sample(local, (q / 2.25).flip(-1), align_corners=True).movedim(
            1, -1
        )
        vote_in = torch.cat([im, maps, valid[..., None].to(V)], -1)
        logits = self.voter(
            vote_in.permute(0, 1, 4, 2, 3).reshape(k * 64, 4, 32, 17)
        ).reshape(k, 64, 32, 17)
        prob = (
            logits.masked_fill(~valid, -1e4).flatten(2).softmax(-1).reshape_as(logits)
        )
        r0 = (prob.sum(-1) * self.rho).sum(-1)
        z0 = (prob.sum(-2) * self.height).sum(-1)
        w = (0.05 + prob.flatten(2).amax(-1) * 10).clamp(max=1.0) * valid.flatten(
            2
        ).any(-1)
        beta, h = plane_fit(self.uv[None] * r0[..., None], z0, w)
        if not curvature:
            h = h * 0
        d = beta[:, 0:1].clamp(-0.6, 0.6)
        slope = self.uv @ beta[:, 1:].clamp(-0.8, 0.8).T
        slope = slope.T
        r = r0
        ent = torch.ones_like(r)
        rho = self.rho[None, None, :]
        for iteration in range(2):
            state = torch.stack([r, h, w, slope, ent, r - r0], -1)
            controls = self.policy(state)
            if not adaptive:
                controls = controls * 0.0
            near = 0.05 + 0.15 * controls[..., 0].sigmoid()
            far = near + 0.05 + 0.15 * controls[..., 1].sigmoid()
            tilt = 0.6 * controls[..., 2].tanh()
            offsets = torch.stack([-far, -near, near * 0, near, far], -1)[:, :, None, :]
            radii = rho[..., None] + tilt[:, :, None, None] * offsets
            zz = (
                (d + h)[:, :, None, None]
                + slope[:, :, None, None] * rho[..., None]
                + offsets
            )
            grid = torch.cat(
                [radii[..., None] * self.uv[None, :, None, None, :], zz[..., None]], -1
            )
            x, ok = sample(V, world(grid), A)
            profiles = x[..., 0]
            contrast = profiles.roll(1, 2) - profiles.roll(-1, 2)
            supports = ok.all(-1)
            supports = supports & supports.roll(1, 2) & supports.roll(-1, 2)
            supports[:, :, [0, -1]] = False
            a, b, mid, e, f = contrast.unbind(-1)
            terms = torch.stack(
                [
                    mid,
                    (b + e) / 2,
                    (b - e).abs(),
                    (a + f) / 2,
                    (a - f).abs(),
                    rho - r0[..., None],
                    rho - r[..., None],
                    profiles[..., 2],
                ],
                -1,
            )
            score = self.scorer(terms).squeeze(-1).masked_fill(~supports, -1e4)
            probability = score.softmax(-1)
            ent = -(probability * probability.clamp_min(1e-10).log()).sum(
                -1
            ) / math.log(32)
            r = cyclic((probability * rho).sum(-1), 0.1 + 1 - ent)
        xy = self.uv[None] * r[..., None]
        points = torch.cat([xy, (d + h + slope * r)[..., None]], -1)
        loop = c[:, None] + R[:, None, None] * torch.bmm(points, B)
        _, inside = sample(V, loop, A)
        return dict(
            loop=loop,
            probability=probability,
            entropy=ent,
            valid=(supports.any(-1) & inside).all(1),
            vote=prob,
            beta=beta,
            height=h,
            controls=controls,
            radii=r,
            spacing=torch.stack([near, far], -1),
        )


class VSD(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = Encoder()
        self.observed = nn.Sequential(block(2, 16), block(16, 16), nn.Conv3d(16, 5, 1))
        self.completion = nn.Sequential(
            block(3, 16), block(16, 16, dilation=(2, 4)), nn.Conv3d(16, 1, 1)
        )
        self.attention = nn.Sequential(nn.Linear(7, 16), nn.SiLU(), nn.Linear(16, 1))
        self.rim = Rim()
        self.register_buffer("grid", cube(25, 2.25))

    def forward(
        self, V, A, k=3, completion=True, topology=True, curvature=True, adaptive=True
    ):
        assert (
            V.ndim == 5 and V.shape[:2] == (1, 1) and A.shape == (4, 4) and 1 <= k <= 8
        )
        raw, null = self.encoder(V)
        c, B, R, heat, prior = proposals(raw, V, A, k)
        q = c[:, None, None, None] + R[:, None, None, None, None] * torch.einsum(
            "xyzi,kih->kxyzh", self.grid, B
        )
        im, ok = sample(V, q, A)
        x = torch.cat([im, ok[..., None].to(V)], -1).movedim(-1, 1)
        logits = self.observed(x)
        lv, rv = logits[:, 0:3].softmax(1)[:, 1:].unbind(1)
        wall, passage = logits[:, 3:5].sigmoid().unbind(1)
        fill = self.completion(blind_input(x, self.grid))[:, 0].sigmoid()
        gap = fill * (1 - wall) * passage * ok
        if not completion:
            gap = gap * 0
        region = (self.grid[..., :2].norm(dim=-1) < 1.0) & (
            self.grid[..., 2].abs() < 0.35
        )
        frac = ok.float().mean((1, 2, 3))
        evidence = gap[:, region].mean(-1)
        sub = (
            slice(None),
            slice(None, None, 2),
            slice(None, None, 2),
            slice(None, None, 2),
        )
        metric = intervention(
            (passage * ok)[sub][:, None],
            lv[sub][:, None],
            rv[sub][:, None],
            self.grid[::2, ::2, ::2],
        )
        if not topology:
            metric = metric * 0
        attention_in = torch.cat(
            [prior[:, None], frac[:, None], evidence[:, None], metric], 1
        )
        scores = heat + self.attention(attention_in).squeeze(1)
        choice = torch.cat([scores, null]).softmax(0)
        result = self.rim(
            V, A, c, B, R, torch.stack([wall, gap], 1), curvature, adaptive
        )
        return dict(
            **result,
            raw=raw,
            center=c,
            frame=B,
            scale=R,
            observed=logits,
            fill=fill,
            gap=gap,
            connectivity=metric,
            choice=choice,
            coverage=frac,
            patch_xyz=q
        )
