"""Radial shape generator from the prior Compact experiment."""

import numpy as np

N = 64


def simulate(n, seed, mode):
    rng = np.random.default_rng(seed)

    def uni(a, b):
        return rng.uniform(a, b, (n, 1))

    t = 2 * np.pi * np.arange(N)[None, :] / N
    truth = uni(17, 23) + np.zeros((n, N))
    for freq, amp in enumerate([2.2, 3.8, 1.5, 0.9, 0.5, 0.3], 1):
        truth += uni(0, amp) * np.cos(freq * t + uni(0, 2 * np.pi))

    def distance():
        return abs(
            (np.arange(N)[None, :] - rng.integers(N, size=(n, 1)) + N // 2) % N - N // 2
        )

    # Include genuine local features in training to limit oversmoothing.
    truth += (
        (uni(0, 1) < 0.35)
        * uni(-3.5, 3.5)
        * np.exp(-0.5 * (distance() / uni(1.3, 3.5)) ** 2)
    )
    d = distance()
    delta = rng.choice([-1, 1], (n, 1)) * uni(3, 7)
    shift = delta * np.exp(-0.5 * (d / uni(1.8, 3.6)) ** 2)
    if mode == "true_bump":
        truth += shift
    width = uni(0.55, 1.1) * rng.uniform(0.8, 1.25, (n, N))
    obs = truth + rng.normal(size=(n, N)) * width
    if mode in ("mixed", "abrupt"):
        corrupt = uni(0, 1) < (0.6 if mode == "mixed" else 1.0)
        obs += corrupt * delta * (d <= rng.integers(1, 5, size=(n, 1)))
    elif mode == "smooth_shift":
        obs += shift
    # Paired stress cases can share identical observed scores. Only the truth changes.
    return tuple(x.astype("f") for x in (truth, obs, width))
