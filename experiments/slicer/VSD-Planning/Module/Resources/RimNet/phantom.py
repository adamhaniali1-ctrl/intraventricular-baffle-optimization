"""Generated radial views. Not acquired MRI or a physical scanner simulator."""

import numpy as np
import torch
from shape import simulate
from ring import features


def group(n, seed, kind, signal=1.0):
    # Synthetic paired controls: equal central observations but different labels.
    if kind == "mix":
        chunks = [
            group(n // 6 + (i < n % 6), seed + 37 * i, k, signal)
            for i, k in enumerate(
                ["clean", "segment", "tilt", "false_edge", "real_edge", "shared"]
            )
        ]
        return tuple(np.concatenate(t) for t in zip(*chunks))
    rng = np.random.default_rng(seed + 700003)
    a = np.arange(64)[None, :] * 2 * np.pi / 64

    def u(lo, hi):
        return rng.uniform(lo, hi, (n, 1))

    def smooth_noise():
        q = rng.standard_normal((n, 64))
        return 0.6 * q + 0.45 * np.roll(q, 1, 1) + 0.45 * np.roll(q, -1, 1)

    y, rough, width = simulate(
        n,
        seed,
        (
            "mixed"
            if kind
            in (
                "segment",
                "tilt",
                "curve",
                "shared",
                "weak",
                "blank_neighbors",
                "lost_side",
            )
            else "clean"
        ),
    )
    center = y.copy()
    if kind in (
        "real_edge",
        "false_edge",
        "shared",
        "tilt",
        "curve",
        "weak",
        "lost_side",
        "blank_neighbors",
    ):
        d = np.abs(
            (np.arange(64)[None, :] - rng.integers(64, size=(n, 1)) + 32) % 64 - 32
        )
        sig = u(1.9, 3.8)
        delta = (
            rng.choice([-1.0, 1.0], size=(n, 1))
            * u(3, 6)
            * np.exp(-0.5 * (d / sig) ** 2)
        )
        center = (y + delta).astype("f")
        rough = (rough + delta).astype("f")
        if kind == "real_edge":
            y = center.copy()
    # Tilt and bend vary continuously with angle. No discrete slope labels.
    tilt = (
        u(-0.6, 0.6)
        + u(0.35, 1.4) * np.sin(a + u(0, 6.28))
        + 0.3 * np.sin(2 * a + u(0, 6.28))
    )
    if kind == "tilt":
        tilt = tilt * 1.35
    bend = u(-0.14, 0.14) + 0.08 * np.sin(2 * a + u(0, 6.28))
    if kind == "curve":
        bend += rng.choice([-1, 1], (n, 1)) * u(0.38, 0.8)
    common = 0.32 * smooth_noise() + u(-0.2, 0.2)
    r = np.arange(48)[None, None, :]
    views = []
    for z in [-2, -1, 0, 1, 2]:
        truth = center if z == 0 or kind == "shared" else y
        edge = truth + z * tilt + z * z * bend + common + u(0.15, 0.65) * smooth_noise()
        span = np.abs(
            (np.arange(64)[None, :] - rng.integers(64, size=(n, 1)) + 32) % 64 - 32
        )
        gain = u(0.7, 1.25) * (1 + 0.20 * np.sin(2 * a + u(0, 6.28)))
        gain *= np.where(span < u(0, 6), u(0.08, 0.6), 1.0)
        if kind == "weak":
            gain *= 0.22
        if kind == "lost_side" and z < 0:
            gain *= 0.0
        image = (
            signal
            * gain[..., None]
            / (1 + np.exp((r - edge[..., None]) / u(0.35, 1.25)[..., None]))
        )
        image += u(-0.22, 0.22)[..., None] * (r - 24) / 24
        image += u(0.05, 0.22)[..., None] * rng.normal(size=image.shape)
        if z and kind == "blank_neighbors":
            image.fill(0.0)
        views.append(image.astype("f"))
    return y, rough, width, np.stack(views, 1)


def tensor(d):
    y, o, w, img = map(torch.from_numpy, d)
    return encode(o, w, img), y


def encode(o, w, img):
    """[batch,5,angle,radius] -> [batch,angle,radius,6]."""
    if img.ndim != 4 or img.shape[1:] != (5, 64, 48):
        raise ValueError("Need [B,5,64,48] profiles")
    z = [features(o, w, img[:, i]) for i in range(5)]
    return torch.stack([z[2][..., 0]] + [v[..., 1] for v in z], -1)
