"""Local voting model for radial sections. The model sees only image intensities."""

import numpy as np, torch
from torch import nn
from scipy.special import expit
from scipy.ndimage import gaussian_filter
from pathlib import Path

torch.set_num_threads(1)
ROOT = Path(__file__).resolve().parent
Z = np.arange(-14, 15) / 16
R = 1 + np.arange(-10, 11) / 16
z = Z[None, :, None]
r = R[None, None, :]


def random_section(rng, r0, z0, slope, hard=False):
    """A dark, finite septal shelf between bright pools in local polar coordinates."""
    n = len(r0)

    def U(low, high):
        return rng.uniform(low, high, (n, 1, 1))

    r0, z0, slope = [a[:, None, None] for a in (r0, z0, slope)]
    rel = z - z0
    deep = r - r0
    sig = U(0.025, 0.085)
    thick = U(0.08, 0.31)
    wall = expit((deep - U(-0.65, 0.65) * rel - U(-0.8, 1) * rel**2) / sig)
    out = U(0.28, 1.3)
    wall *= expit((out - deep) / sig)
    profile = rel - (slope + U(-0.23, 0.23)) * deep - U(-0.55, 0.55) * deep**2
    wall *= expit((thick - abs(profile)) / sig)
    img = (
        U(0.6, 1.1)
        + U(-0.14, 0.14) * rel
        + U(-0.20, 0.20) * deep
        - U(0.45, 0.98) * wall
    )
    for _ in range(3 if hard else 2):
        # Random distracting boundaries that are unrelated to the target.
        a = (r - U(0.35, 1.7)) / U(0.05, 0.33)
        b = (z - U(-0.9, 0.9)) / U(0.05, 0.44)
        img -= (
            U(0.08, 0.72)
            * (U(0, 1) < (0.8 if hard else 0.5))
            * np.exp(-0.5 * (a * a + b * b))
        )
    img += rng.normal(size=img.shape) * U(0.035, 0.17 if hard else 0.12)
    return gaussian_filter(img, (0, 0.52, 0.52)).astype("f")


def examples(n, seed):
    rng = np.random.default_rng(seed)
    rc = rng.uniform(0.58, 1.42, n)
    zc = rng.uniform(-0.68, 0.68, n)
    X = random_section(rng, rc, zc, rng.uniform(-0.5, 0.5, n))
    t = np.exp(
        -0.5
        * (
            ((r - rc[:, None, None]) / 0.065) ** 2
            + ((z - zc[:, None, None]) / 0.075) ** 2
        )
    )
    return torch.from_numpy(X[:, None]), torch.from_numpy(
        (t / t.sum((1, 2), keepdims=True)).astype("f")
    )


class Vote(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(1, 8, 5, padding=2, padding_mode="replicate"),
            nn.SiLU(),
            nn.Conv2d(8, 8, 3, padding=2, dilation=2, padding_mode="replicate"),
            nn.SiLU(),
            nn.Conv2d(8, 8, 3, padding=3, dilation=3, padding_mode="replicate"),
            nn.SiLU(),
            nn.Conv2d(8, 1, 1, bias=False),
        )

    def forward(self, x):
        y = self.conv(x - 0.5)[:, 0]
        return y.flatten(1).log_softmax(1).reshape_as(y)


def train(seed):
    torch.manual_seed(seed)
    model = Vote()
    opt = torch.optim.AdamW(model.parameters(), lr=0.007)
    X, t = examples(4608, 772100)
    V, T = examples(512, 772101)
    best = 1e9
    for epoch in range(9):
        if epoch == 6:
            opt.param_groups[0]["lr"] = 0.002
        for ix in torch.randperm(len(t)).split(64):
            loss = -(model(X[ix]) * t[ix]).sum() / len(ix)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 3.0, error_if_nonfinite=True
            )
            opt.step()
        with torch.no_grad():
            val = float(-(model(V) * T).sum() / len(T))
        print(seed, epoch, val, flush=True)
        if val < best:
            best = val
            torch.save(model.state_dict(), ROOT / f"vote{seed}.pt")


def restore(seed):
    m = Vote()
    m.load_state_dict(
        torch.load(ROOT / f"vote{seed}.pt", weights_only=True, map_location="cpu")
    )
    return m.eval()


if __name__ == "__main__":
    for seed in [12, 37, 89]:
        train(seed)
