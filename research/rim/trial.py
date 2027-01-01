"""One additional feature and two fixed alignment controls. No retuning on test."""

import csv, numpy as np, torch
from aligned import Linked, aggregate
from train import SEEDS, load, ROOT
from phantom import tensor, group, encode
from ring import decode, marginals


def get(m, s):
    if m == "link" or m == "off":
        net = Linked()
        net.load_state_dict(
            torch.load(ROOT / f"link_{s}.pt", map_location="cpu", weights_only=True)
        )
        return net.eval()
    return load(m if m == "stack" else "paired", s)


def write(name, head, rows):
    with open(name + ".csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head.split())
        w.writerows(rows)


@torch.no_grad()
def score(m, net, x):
    def f(t):
        if m == "bend":
            return aggregate(net, t, curves=(-0.25, 0.0, 0.25))
        if m == "off":
            return aggregate(net, t, zero=True)
        if m == "fine":
            a = aggregate(net, t)
            # Supplement the integer bank with +/-0.5 and +/-1.5, without counting 0 twice.
            from aligned import bank

            p = bank(t, step=0.5, link=False)
            v = net.score(p[..., [1, 3], :]).squeeze(-1)
            w = net.score(bank(t, step=0.75, link=False)[..., [0, 4], :]).squeeze(-1)
            return torch.logsumexp(
                torch.cat([a.unsqueeze(-1) + np.log(5), v, w], -1), -1
            ) - np.log(9)
        return net(t)[0]

    return torch.cat([f(t) for t in x.split(12)])


def twins(n, seed):
    f, r = [group(n, seed, k) for k in ("false_edge", "real_edge")]
    assert np.array_equal(f[3][:, 2], r[3][:, 2])
    return tuple(np.concatenate(t) for t in zip(f, r))


def pair_stats(pred, y):
    p, q = np.split(pred, 2)
    a, b = np.split(y, 2)
    ix = np.arange(len(a)), abs(a - b).argmax(1)
    both = (abs(p[ix] - a[ix]) < abs(p[ix] - b[ix])) & (
        abs(q[ix] - b[ix]) < abs(q[ix] - a[ix])
    )
    region = abs(a - b) >= 1
    sector = ((abs(p - a) + abs(q - b)) * region).sum(1) / 2 / region.sum(1)
    return both, sector


@torch.no_grad()
def trial():
    results = {}
    rows = []
    vx, vy = tensor(group(120, 53100, "mix"))
    X, Y = tensor(group(360, 678210, "mix"))
    T, Z = tensor(twins(240, 678610))
    challenge = [
        tensor(group(120, 679100 + i * 200, k))
        for i, k in enumerate(["curve", "lost_side", "shared", "tilt"])
    ]
    for m in ["paired", "stack", "link", "off", "fine", "bend"]:
        for s in SEEDS:
            net = get(m, s)
            v = score(m, net, vx)
            best = min(
                [0.125, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, net(vx[:1])[1].item()],
                key=lambda h: float((decode(v, h) - vy).abs().mean()),
            )
            if m == "off":
                best = next(r[3] for r in rows if r[:3] == ["link", s, "validation"])
            outputs = [score(m, net, x) for x in [X, T] + [c[0] for c in challenge]]
            saved = {}
            for rule, h in [("validation", best), ("common", 0.5)]:
                if h not in saved:
                    p, q, *other = [decode(u, h).numpy() for u in outputs]
                    saved[h] = [
                        abs(p - Y.numpy()).mean(1),
                        *pair_stats(q, Z.numpy()),
                        *[
                            abs(d - c[1].numpy()).mean(1)
                            for d, c in zip(other, challenge)
                        ],
                    ]
                results[m, s, rule] = saved[h]
                rows.append([m, s, rule, h, *[d.mean() for d in saved[h]]])
        print(m, np.mean([a[4:] for a in rows[-6::2]], 0), flush=True)
    names = "mix both sector curve lost_side shared tilt"
    write("trial", "model seed rule smooth " + names, rows)
    rng = np.random.default_rng(137012)
    out = []
    for rule in ("validation", "common"):
        for m in ["stack", "link", "off", "fine", "bend"]:
            for i, k in enumerate(names.split()):
                a, b = [
                    np.mean([results[u, s, rule][i] for s in SEEDS], 0)
                    for u in [m, "paired"]
                ]
                delta = a - b
                diffs = delta[rng.integers(len(delta), size=(3000, len(delta)))].mean(1)
                out.append(
                    [
                        m,
                        rule,
                        k,
                        a.mean(),
                        b.mean(),
                        delta.mean(),
                        *np.percentile(diffs, [2.5, 97.5]),
                    ]
                )
    write(
        "differences",
        "candidate rule metric candidate_mean paired_mean delta low high",
        out,
    )


if __name__ == "__main__":
    trial()
