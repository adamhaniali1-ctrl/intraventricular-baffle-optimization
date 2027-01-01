from final_data import *
from model import BaffleGraph, coupling, F, nn
from train import calibrate

seeds = (27, 43, 71)
modes = ("graph", "sum", "sum_local", "grid_local", "aux", "sum_shared")


class StudyNet(BaffleGraph):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        if mode != "graph":
            self.local = nn.Sequential(nn.Linear(16, 8), nn.SiLU(), nn.Linear(8, 1))
        if mode not in ("graph", "aux"):
            del self.squeeze, self.heads
        if mode == "sum_shared":
            del self.gate, self.bridge

    def forward(self, x, live, V, p, grid, energy, approx, room):
        # The 1-D encoder uses the same adjacent-section filters on both routes.
        if self.mode == "graph":
            return super().forward(x, live, V, p), None
        mask = live[..., None]
        x = x.clone()
        x[
            :, 1, :, 5
        ] *= -1  # reflect B to orient its fixed outer boundary below the patch
        h = F.silu(self.stem(x)) * mask
        for layer in self.along[:2]:
            h = layer(h, mask)
        if self.mode != "sum_shared":
            ab, ba = coupling(V)
            peer = torch.stack([ab @ h[:, 1], ba @ h[:, 0]], dim=1)
            h = (
                h
                + torch.sigmoid(self.gate(torch.cat([h, peer], -1))) * self.bridge(peer)
            ) * mask
        h = self.along[2](h, mask)
        seed = energy if self.mode in ("grid_local", "aux") else approx
        q = (seed.clamp_min(1.0e-9)).log() + self.local(h).squeeze(-1)
        q = q.masked_fill(~live, -80.0)
        bins = q.reshape(len(x), 2, 14, 2).logsumexp(-1)
        attribution = bins.log_softmax(-1)
        if self.mode == "aux":
            z = (self.squeeze(h) * mask).reshape(len(x), 2, 7, 4, 4).mean(3).flatten(2)
            correction = torch.cat(
                [layer(z[:, i]) for i, layer in enumerate(self.heads)], -1
            )
        else:
            correction = bins.logsumexp(-1)
        return self.offset + self.slope * p + correction, attribution


def training(n):
    idx = list(range(0, 24, 2))
    g = [features(k, idx) for k in trainids[:n]]
    X = tuple(torch.cat(z) for z in zip(*g))
    t = torch.tensor(
        np.vstack([outcomes(k, idx) for k in trainids[:n]]), dtype=torch.float32
    ).log()
    frac = torch.tensor(
        np.vstack([local(k, idx) for k in trainids[:n]]), dtype=torch.float32
    )
    r = torch.tensor(
        [i * 12 + int(z[-1].argmax()) for i, z in enumerate(g)]
    ).repeat_interleave(12)
    return X, t, frac, r


def fit(n, mode, seed, data):
    X, t, frac, r = data
    torch.manual_seed(seed)
    m = StudyNet(mode)
    m.set_baseline(*calibrate(X[3], t))
    opt = torch.optim.AdamW(m.parameters(), lr=0.005, weight_decay=0.01)
    for it in range(150):
        opt.zero_grad(set_to_none=True)
        z, logshare = m(*X)
        loss = F.huber_loss(z - z[r], t - t[r]) + 0.25 * F.huber_loss(z, t)
        if mode not in ("graph", "sum"):
            loss = (
                loss
                + 0.04
                * torch.sum(
                    frac * (frac.clamp_min(1e-9).log() - logshare), dim=-1
                ).mean()
            )
        loss.backward()
        opt.step()
    torch.save(m.state_dict(), f"weights_final/{mode}_{n}_{seed}.pt")
    return dict(
        n=n,
        mode=mode,
        seed=seed,
        params=sum(a.numel() for a in m.parameters()),
        end_loss=float(loss.detach()),
    )


def loadmodels(mode, n):
    out = []
    for seed in seeds:
        m = StudyNet("graph" if mode == "frozen" else mode)
        path = ROOT / (
            f"weights7/centered_{seed}.pt"
            if mode == "frozen"
            else f"weights_final/{mode}_{n}_{seed}.pt"
        )
        m.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
        out.append(m.eval())
    return out


def run():
    Path("weights_final").mkdir(exist_ok=True)
    stats = []
    for n in [10, 5]:
        data = training(n)
        a, b = calibrate(data[0][4], data[1])
        np.save(f"weights_final/grid_{n}.npy", np.stack([a.numpy(), b.numpy()]))
        for mode in modes:
            for seed in seeds:
                stats.append(fit(n, mode, seed, data))
            print(stats[-1], flush=True)
    write("fit_final.csv", stats)


if __name__ == "__main__":
    run()
