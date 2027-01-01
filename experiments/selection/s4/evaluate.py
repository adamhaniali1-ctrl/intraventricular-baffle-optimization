"""Shortlist replay. All models spend one choice in exactly the same way."""

from train import *
from itertools import combinations
import math


def write(name, rows):
    with open(name + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def rank_errors(p, y):
    i, j = np.triu_indices(len(p), 1)
    return ((p[i] - p[j]) * (y[i] - y[j]) < 0).sum(0)


def pick(yhat, cap, room, ids, anchor=None):
    order = sorted(range(len(ids)), key=lambda j: (-room[j], ids[j]))
    ix = order[0]
    if yhat is None:
        return order[:4]
    pred = yhat.copy()
    if anchor is not None:
        pred += anchor - pred[ix]

    def key(j):
        a, b = pred[j]
        return (0, a, b) if b <= np.log(cap) else (1, b, a)

    return [ix] + sorted(order[1:], key=key)[:3]


def features(Z):
    x, live, V, old, F = [a[:102].numpy() for a in Z]
    # Predeclared small competitor. Keep inlet/outlet heights separate for A.
    parts = [
        old,
        x[:, 0, 5:7, 0].mean(1, keepdims=True),
        x[:, 0, 21:23, 0].mean(1, keepdims=True),
        x[:, 0, :, 0].mean(1, keepdims=True),
        x[:, 1, :, 0].std(1, keepdims=True),
    ]
    return np.column_stack(parts).astype(float)


def forecast(mode, k, Z, y, train, seed):
    if mode in ("ridge", "gp"):
        D = features(Z)
        a, b = D[train], D[~train]
        avg = a.mean(0)
        std = a.std(0) + 1.0e-8
        a = (a - avg) / std
        b = (b - avg) / std

        def kernel(u, v):
            K = np.einsum("ij,kj->ik", u, v) / a.shape[1]
            if mode == "gp":
                K += np.exp(-0.5 * ((u[:, None, :] - v[None, :, :]) ** 2).mean(-1))
            return K

        w = np.linalg.solve(
            kernel(a, a) + 0.05 * np.eye(len(a)), y[train] - y[train].mean(0)
        )
        return y[train].mean(0) + np.einsum("ij,jk->ik", kernel(b, a), w)
    if mode in ("score", "resistor", "room"):
        p = (
            Z[3][:102]
            if mode != "resistor"
            else torch.from_numpy(np.load("graph.npz")["r"][:102])
        )
        slope, b = calibrate(p[train], torch.tensor(y[train]))
        return (p[~train] * slope + b).numpy()
    return np.mean(
        [
            np.load(f"pred/{mode}_{k}_{s}.npy")[:34]
            for s in (seeds if seed == "ensemble" else [seed])
        ],
        0,
    ).astype(float)


def run(modes):
    torch.set_num_threads(1)
    g, Z, _ = data()
    y = np.log([[float(a["A"]), float(a["B"])] for a in g])
    decisions = []
    scores = []
    output = []
    for mode in ["room", "score", "ridge", "gp", "resistor"] + modes:
        for seed in (["ensemble"] if mode not in modes else ["ensemble", *seeds]):
            for k in studies:
                train = np.array([r["study"] != k for r in g])
                t = y[~train]
                ids = [a["design"] for a in g if a["study"] == k]
                cap = float(next(a["cap"] for a in g if a["study"] == k))
                room = np.array([float(r["min_area_B"]) for r in g if r["study"] == k])
                p = forecast(mode, k, Z, y, train, seed)
                err = rank_errors(p, t)
                if mode != "room":
                    er = np.abs(np.expm1(p - t)) * 100
                    scores.append(
                        dict(
                            mode=mode,
                            seed=seed,
                            study=k,
                            A=err[0],
                            B=err[1],
                            mapeA=er[:, 0].mean(),
                            mapeB=er[:, 1].mean(),
                        )
                    )
                    if seed == "ensemble":
                        for j, name in enumerate(ids):
                            output.append(
                                dict(
                                    mode=mode,
                                    study=k,
                                    id=name,
                                    predA=np.exp(p[j, 0]),
                                    predB=np.exp(p[j, 1]),
                                )
                            )
                first = pick(None, cap, room, ids)[0]
                for anchored in (True, False):
                    for frac in (0.95, 1.0, 1.05, 1.10, 1.20):
                        c = cap * frac
                        idx = pick(
                            p if mode != "room" else None,
                            c,
                            room,
                            ids,
                            t[first] if anchored else None,
                        )
                        assert len(set(idx)) == 4 and idx[0] == first
                        ok = np.where(t[:, 1] <= np.log(c))[0]
                        hit = [j for j in idx if j in ok]
                        best = lambda v: min(v, key=lambda j: t[j, 0])
                        excess = (
                            100 * np.expm1(t[best(hit), 0] - t[best(ok), 0])
                            if hit
                            else ""
                        )
                        decisions.append(
                            dict(
                                mode=mode,
                                seed=seed,
                                study=k,
                                anchored=int(anchored),
                                factor=frac,
                                n=len(ok),
                                picks=" ".join(ids[j] for j in idx),
                                hit=int(bool(hit)),
                                extra=excess,
                            )
                        )
    write("decisions", decisions)
    write("metrics", scores)
    write("predictions", output)
    summary = []
    for mode in dict.fromkeys(q["mode"] for q in decisions):
        for seed in dict.fromkeys(q["seed"] for q in decisions if q["mode"] == mode):
            r = [q for q in scores if q["mode"] == mode and q["seed"] == seed]
            line = dict(mode=mode, seed=seed)
            for m in ["A", "B", "mapeA", "mapeB"]:
                line[m] = (
                    (
                        sum(a[m] for a in r)
                        if len(m) == 1
                        else round(np.mean([a[m] for a in r]), 3)
                    )
                    if r
                    else ""
                )
            for flag in (1, 0):
                group = [
                    a
                    for a in decisions
                    if a["mode"] == mode
                    and a["seed"] == seed
                    and a["anchored"] == flag
                    and a["n"]
                ]
                assert len(group) == 13
                vals = [a["extra"] for a in group if a["hit"]]
                for name, value in [
                    ("hits", len(vals)),
                    ("best", vals.count(0)),
                    ("avg", np.mean(vals)),
                    ("max", max(vals)),
                ]:
                    line[name + str(flag)] = round(value, 3)
            summary.append(line)
    write("summary", summary)


if __name__ == "__main__":
    run(sys.argv[1:] or MODES)
