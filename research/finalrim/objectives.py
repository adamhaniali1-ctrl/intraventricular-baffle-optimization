"""Training primitives. All external contour and voxel targets stay outside forward()."""

import torch
from torch.nn import functional as F


def heat_loss(logits, target):
    # Soft Dice plus voxel BCE, valid for a known negative (zero target).
    p = logits.sigmoid()
    return (
        F.binary_cross_entropy_with_logits(logits, target)
        + 1
        - (2 * (p * target).sum() + 1) / ((p.square() + target.square()).sum() + 1)
    )


def maps_loss(out, labels, wall, passage, observed_valid, filled=None, fill_valid=None):
    # labels 0 other, 1 LV, 2 RV. Only supervise where all targets exist.
    a = out["observed"]
    v = observed_valid.bool()
    if not v.any():
        raise ValueError("Omit map loss without known labels")
    chamber = F.cross_entropy(a[:, :3].movedim(1, -1)[v], labels[v])
    tissue = F.binary_cross_entropy_with_logits(a[:, 3][v], wall[v])
    route = F.binary_cross_entropy_with_logits(a[:, 4][v], passage[v])
    loss = (chamber + tissue + route) / 3
    if filled is not None:
        if fill_valid is None or not fill_valid.any():
            raise ValueError("Required completion support missing")
        loss = loss + F.binary_cross_entropy(
            out["fill"][fill_valid], filled[fill_valid]
        )
    return loss


def symmetric_mm(pred, truth):
    d = torch.cdist(pred, truth)
    return (d.amin(-1).mean(-1) + d.amin(-2).mean(-1)) / 2


def selection_loss(out, ref=None, confirmed_negative=False):
    # The final class means no usable candidate. The loss is never used for unknown cases.
    if ref is None and not confirmed_negative:
        raise ValueError("Unknown reference")
    if ref is not None and confirmed_negative:
        raise ValueError("Conflicting labels")
    p = out["choice"]
    if confirmed_negative:
        return -p[-1].clamp_min(1.0e-9).log()
    c = ref["center"]
    r = ref["radius"]
    n = ref["normal"]
    if r <= 0:
        raise ValueError("Bad radius")
    delta = (out["center"] - c).norm(dim=1) / r
    j = int(delta.detach().argmin())
    match = bool(delta[j].detach() <= 1 and out["valid"][j])
    target = j if match else len(p) - 1
    ce = -p[target].clamp_min(1.0e-9).log()
    # Pose supervision remains available during warm-up, even on a missed proposal.
    pose = (
        F.smooth_l1_loss(out["center"][j] / r, c / r)
        + (out["scale"][j] / r).log().abs()
        + (1 - (out["frame"][j, 2] @ n).square())
    )
    loss = ce + 0.5 * pose
    if match:
        loop = out["loop"][j]
        shape = symmetric_mm(loop, ref["loop"]) / r
        bend = ((loop.roll(1, 0) - 2 * loop + loop.roll(-1, 0)) / r).square().mean()
        loss = loss + 2 * shape + 0.05 * bend
    return loss


def vote_loss(out, j, depth_bin, radius_bin, visible):
    # Supervise only rays with a single valid intersection.
    v = visible.bool()
    if not v.any():
        raise ValueError("No visible target sectors")
    i = torch.where(v)[0]
    r = radius_bin[i]
    return -(
        out["vote"][j, i, r, depth_bin[i]].clamp_min(1e-10).log()
        + out["probability"][j, i, r].clamp_min(1e-10).log()
    ).mean()
