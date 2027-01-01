"""No patient data. Verify geometry, interaction, MRI-only input and checkpoints."""

import numpy as np, torch
from direct import MODES, Direct
from fit_direct import SEEDS
from predict_direct import unproject, evaluate, model
from scan import D
from automatic import SHIFTS, translate


def run():
    # Oblique scan with anisotropic spacing and reflected frame.
    T = np.array([[0.0, -6, 0], [4, 0, 0], [0, 0, -7]])
    n = np.array([0.1, -0.8, 0.4])
    n /= np.linalg.norm(n)
    for sign in (1.0, -1.0):
        v = T.T @ (n * sign)
        v /= np.linalg.norm(v)
        dyad = np.outer(v, v)
        r = 9.5
        q = np.r_[
            dyad[np.triu_indices(3)], np.log(r / np.cbrt(abs(np.linalg.det(T))) / 1.6)
        ]
        u, s, gap = unproject(q, T)
        assert abs(n @ u) > 1 - 1e-10 and abs(s - r) < 1e-10 and abs(gap - 1) < 1e-10
    for shift in SHIFTS:
        z = np.zeros(tuple(D))
        z[12, 16, 20] = 1
        assert np.array_equal(z, translate(translate(z, shift), -shift))
    for name in MODES:
        for seed in SEEDS:
            net = model(name, seed)
            w = net.probes().detach()
            assert (w[:, :, 1, 1, 1] == 0).all() and torch.allclose(
                w.sum((1, 2, 3, 4)), torch.ones(8)
            )
            if name == "opposed":
                assert torch.allclose(w[:4], w[4:].flip((2, 3, 4)))
            if name == "free":
                assert not torch.allclose(w[:4], w[4:].flip((2, 3, 4)))
            z, h = net(torch.zeros(1, 1, *D))
            assert (
                z.shape == (1, 4, *D)
                and h.shape == (1, 7, *(D // 2))
                and torch.isfinite(h).all()
            )
            out, _ = evaluate(np.zeros((20, 20, 20), dtype="f"), np.eye(4), name, seed)
            assert out["status"] == "review" and out["loop_ras_mm"] is None
    print("All direct-model tests passed")


if __name__ == "__main__":
    run()
