"""Compact VSD rim research model. Inputs are aligned radial profiles on an existing chart.
No ventricular segmentation, automatic localization or clinical calibration is provided.
"""

import torch
from torch import nn
from torch.nn import functional as F


def features(radius, width, profiles):
    """Input B x A radii/widths in bins and B x A x K intensities (bright inside).
    Return B x A x K x 2: robust geometry score and inside-minus-outside contrast.
    """
    if (
        profiles.ndim != 3
        or radius.shape != profiles.shape[:2]
        or width.shape != radius.shape
    ):
        raise ValueError("Expected profiles [B,A,K], radius and width [B,A]")
    if (
        profiles.size(2) < 8
        or profiles.size(1) < 3
        or not all(torch.isfinite(a).all() for a in (profiles, radius, width))
    ):
        raise ValueError("Insufficient or nonfinite input")
    if (
        (width <= 0).any()
        or (radius < 0).any()
        or (radius > profiles.size(-1) - 1).any()
    ):
        raise ValueError("Invalid width or radius")
    bins = torch.arange(profiles.size(-1), device=radius.device, dtype=radius.dtype)
    z = (bins - radius[..., None]) / width[..., None]
    g = -torch.log1p(z.square())
    # Use a common intensity scale across the chart, never a reference annotation.
    scale = profiles.std(dim=(1, 2), keepdim=True).clamp_min(1e-5)
    q = F.pad(profiles, (2, 2), mode="replicate")
    e = (q[:, :, :-4] + q[:, :, 1:-3] - q[:, :, 3:-1] - q[:, :, 4:]) / (4 * scale)
    return torch.stack((g, e.clamp(-2, 2)), dim=-1)


def log_partition(u, lam):
    """Differentiable cyclic sum-product via the trace of a product of transfer matrices.
    Diagonal scaling keeps the product in range. Full quadratic transitions.
    """
    u = u.double()
    k = u.size(-1)
    x = torch.arange(k, device=u.device, dtype=u.dtype)
    T = torch.exp(
        -torch.as_tensor(lam, device=u.device)[..., None, None]
        * (x[:, None] - x[None, :]).square()
    )
    offset = u.amax(-1, keepdim=True).detach()
    M = torch.exp(u - offset).unsqueeze(-1) * T
    total = offset.sum((1, 2))
    while M.size(1) > 1:
        n = M.size(1) // 2
        pair = M[:, : 2 * n : 2] @ M[:, 1 : 2 * n : 2]
        scale = pair.amax(dim=(-1, -2), keepdim=True).detach().clamp_min(1e-280)
        total = total + scale.log().sum((1, 2, 3))
        pair = pair / scale
        M = torch.cat((pair, M[:, -1:]), 1) if M.size(1) % 2 else pair
    mass = M[:, 0].diagonal(dim1=-2, dim2=-1).sum(-1)
    if not (mass > 0).all():
        raise FloatingPointError("Partition underflow. Check score scale.")
    return total + mass.log()


def nll(u, lam, r):
    """Negative log probability of the complete quantized reference contour per direction."""
    y = r.round().long()
    if y.min() < 0 or y.max() >= u.size(-1):
        raise ValueError("Reference outside chart")
    score = u.gather(-1, y[..., None]).squeeze(-1).double().sum(1)
    cost = (lam.double() * (y - y.roll(-1, 1)).double().square()).sum(1)
    return ((log_partition(u, lam) - score + cost) / u.size(1)).mean()


def marginals(u, lam):
    """Model probabilities, not calibrated estimates of anatomical correctness."""
    with torch.enable_grad():
        v = u.detach().double().requires_grad_(True)
        return torch.autograd.grad(log_partition(v, lam).sum(), v)[0]


@torch.no_grad()
def decode(u, lam):
    """Exact cyclic MAP using an open-chain bound to prune starting states."""
    u = u.double()
    b, n, k = u.shape
    x = torch.arange(k, device=u.device, dtype=u.dtype)
    T = -(x[:, None] - x[None, :]).square()
    scale = torch.as_tensor(lam, device=u.device).expand(b, n)
    last = u[:, -1]
    for i in range(n - 2, -1, -1):
        last = (last[:, None, :] + scale[:, i, None, None] * T).amax(2) + u[:, i]
    order = last.argsort(descending=True)
    best = u.new_full((b,), -torch.inf)
    path = torch.zeros((b, n), dtype=torch.long, device=u.device)
    for j in range(k):
        start = order[:, j]
        ids = (
            (last.gather(1, start[:, None]).flatten() >= best - 1e-10)
            .nonzero()
            .flatten()
        )
        if not len(ids):
            break
        start = start[ids]
        q = u[ids, -1] + scale[ids, -1, None] * T[start]
        pointers = []
        for i in range(n - 2, -1, -1):
            q, arg = (q[:, None, :] + scale[ids, i, None, None] * T).max(2)
            q = q + u[ids, i]
            pointers.append(arg)
        val = q.gather(1, start[:, None]).flatten()
        good = (val > best[ids]).nonzero().flatten()
        if not len(good):
            continue
        rows = ids[good]
        best[rows] = val[good]
        p = start[good]
        path[rows, 0] = p
        for i, arg in enumerate(reversed(pointers), 1):
            p = arg[good, p]
            path[rows, i] = p
    return path
