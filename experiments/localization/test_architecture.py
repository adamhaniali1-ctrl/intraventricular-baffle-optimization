"""Fast checks without any dataset files."""

import itertools, numpy as np, torch
from curved import residual
from uncertainty import sample_ring
from ring import marginals
from train_pairs import agreement
from architecture import analyze


def test():
    # Compare complete loop frequencies with enumeration, explicitly including closure.
    u = np.array([[0.2, 0.5], [-0.2, 0.7], [0.45, -0.3], [0.1, 0.6]])
    paths = np.array(list(itertools.product([0, 1], repeat=4)))
    logp = u[np.arange(4), paths].sum(1) - 0.5 * (
        (paths - np.roll(paths, 1, axis=1)) ** 2
    ).sum(1)
    p = np.exp(logp)
    p /= p.sum()
    x = sample_ring(u, 0.5, 100000)
    observed = np.bincount(x @ np.array([8, 4, 2, 1]), minlength=16) / len(x)
    err = np.max(abs(observed - p))
    assert err < 0.005
    q = marginals(torch.from_numpy(u[None]), 0.5)[0, :, 1].numpy()
    assert np.max(abs(q - (paths * p[:, None]).sum(0))) < 1e-10
    print("Maximum complete-loop frequency error", err)
    # Straight plane and an imposed two-lobed height variation.
    a = np.arange(64) * np.pi / 32
    xy = np.c_[8 * np.cos(a), 6 * np.sin(a)]
    tilt = 1 + 0.2 * xy[:, 0] - 0.1 * xy[:, 1]
    truth = 1.5 * np.cos(2 * a)
    assert np.max(abs(residual(xy, tilt, np.ones(64)))) < 1.0e-9
    h = residual(xy, tilt + truth, np.ones(64))
    rms = np.sqrt(np.mean((h - truth) ** 2))
    print("Synthetic height RMS error in mm", rms)
    assert rms < 0.025 and abs(h.sum()) < 1.0e-9 and np.max(abs(xy.T @ h)) < 1.0e-9
    # Overlap must score zero in either order for equal physical fields.
    g = torch.arange(4 * 12**3, dtype=torch.float32).reshape(4, 12, 12, 12)
    for k in range(3):
        for shift in (2, -2):
            b = torch.roll(g, -shift, k + 1)
            assert agreement(torch.stack((g, b)), k, shift).item() == 0
            assert agreement(torch.stack((g, g)), k, shift).item() > 0
    out = analyze(np.zeros((20, 20, 20), dtype="f"), np.eye(4))
    assert (
        out["status"] == "review"
        and out["conditional_shape"] is None
        and out["loop_ras_mm"] is None
    )
    print("All tests passed")


if __name__ == "__main__":
    test()
