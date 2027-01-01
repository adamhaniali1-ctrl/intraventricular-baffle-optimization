from train import *
from edit import PatchEdit, VARIANTS


def refs(g):
    return np.array(
        [
            min(
                [i for i, v in enumerate(g) if v["study"] == r["study"]],
                key=lambda i: (-float(g[i]["min_area_B"]), g[i]["design"]),
            )
            for r in g
        ]
    )


def fit(args):
    mode, k, seed = args
    torch.set_num_threads(1)
    torch.manual_seed(seed)
    g, Z, y = data()
    it = np.array([a["study"] != k for a in g])
    train = tuple(a[: len(g)][it] for a in Z)
    r = refs([a for a in g if a["study"] != k])
    test = refs([a for a in g if a["study"] == k])
    tgt = y[it]
    net = PatchEdit()
    net.set_baseline(*calibrate(train[3], tgt))
    opt = torch.optim.AdamW(net.parameters(), lr=0.005, weight_decay=0.01)
    for step in range(150):
        opt.zero_grad(set_to_none=True)
        pred = net(*train, mode, r)
        # Train on both the reference-relative task and original pressures
        loss = torch.nn.functional.huber_loss(
            pred - pred[r], tgt - tgt[r]
        ) + 0.25 * torch.nn.functional.huber_loss(pred, tgt)
        loss.backward()
        opt.step()
    with torch.no_grad():
        pred = net(
            *(a[np.tile(~it, 2)] for a in Z), mode, np.r_[test, test + 34]
        ).numpy()
    assert pred.shape == (68, 2) and np.isfinite(pred).all()
    np.save(f"pred/{mode}_{k}_{seed}.npy", pred)
    if mode == "centered":
        # Only the active Stage 3 graph is needed for both finalist checkpoints.
        from model import BaffleGraph

        model = BaffleGraph()
        model.load_state_dict(
            {key: v for key, v in net.state_dict().items() if key in model.state_dict()}
        )
        with torch.no_grad():
            pr = model(*(a[np.tile(~it, 2)] for a in Z[:4])).numpy()
        np.testing.assert_allclose(pr, pred, atol=1e-6)
        Path("weights").mkdir(exist_ok=True)
        torch.save(model.state_dict(), f"weights/{mode}_{k}_{seed}.pt")
    return args


if __name__ == "__main__":
    Path("pred").mkdir(exist_ok=True)
    jobs = [(m, k, seed) for m in VARIANTS for k in studies for seed in seeds]
    with ProcessPoolExecutor(3) as ex:
        for arg in ex.map(fit, jobs):
            print(arg, flush=True)
