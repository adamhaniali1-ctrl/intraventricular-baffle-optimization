from models_final import *
from policy import Candidates, estimate
from scipy.special import ndtr
from functools import lru_cache
from dataclasses import dataclass
from math import sqrt


@lru_cache(None)
def ensemble(mode, n):
    return loadmodels(mode, n)


def forward(Ft, mode, n=10):
    x, mask, V, p, grid, energy, approx, room = Ft
    if mode in ("frozen", "frozenSimple"):
        g = np.load(ROOT / "gridfit7.npy")
        rb = np.polyval(g, grid[:, 1].numpy().astype(float))
    else:
        a, b = np.load(ROOT / f"weights_final/grid_{n}.npy")
        g = grid.numpy().astype(float) * a + b
        rb = g[:, 1]
    if mode in ["simple", "simple75", "grid"]:
        a = ensemble("graph", n)[0]
        arr = (a.offset + a.slope * p).numpy().astype(float)
        if mode == "simple75":
            arr[:, 1] = arr[:, 1] * 0.75 + 0.25 * rb
        return (g if mode == "grid" else arr)[None], None
    if mode == "frozenSimple":
        a = ensemble("frozen", n)[0]
        arr = (a.offset + a.slope * p).numpy().astype(float)
        arr[:, 1] = 0.75 * arr[:, 1] + 0.25 * rb
        return arr[None], None
    preds = []
    lines = []
    with torch.no_grad():
        for net in ensemble(mode, n):
            v, profile = net(*Ft)
            a = v.numpy().astype(float)
            a[:, 1] = 0.75 * a[:, 1] + 0.25 * rb
            preds.append(a)
            if profile is not None:
                lines.append(profile.exp().numpy())
    return np.stack(preds), np.mean(lines, 0) if lines else None


@lru_cache(None)
def predict(k, mode="graph", n=10):
    F = features(k)
    pred, lines = forward(F, mode, n)
    return (
        Candidates(
            [f"{k:03}-{j:02}" for j in range(len(pred[0]))],
            F[-1].numpy(),
            pred,
            F[3].numpy(),
        ),
        lines,
    )


def restrict(c, index):
    return Candidates(
        [c.ids[i] for i in index], c.room[index], c.logpred[:, index], c.geom[index]
    )


def forecast(c, p, s, cal):
    if not p:
        return c.mean, np.sqrt(c.logpred.var(0) + np.array([0.08, 0.04]) ** 2)
    if cal == "local":
        mu, seed = estimate(c, p, s, True)
        r = np.log(s) - c.mean[p]
        w = 1 / (0.04 + c.d2[:, p])
        w /= w.sum(1, keepdims=True)
        return mu, np.sqrt(seed**2 + np.maximum(w @ (r * r) - (w @ r) ** 2, 0))
    if cal == "gp":
        # Constant offset plus a squared-exponential kernel on normalized shape / prediction distances.
        K = 1 + np.exp(-0.5 * c.d2)
        H = K[:, p]
        W = np.linalg.solve(H[p] + 0.06 * np.eye(len(p)), H.T).T
        mu = c.mean + W @ (np.log(s) - c.mean[p])
        var = np.maximum(0.06 + 2 - (W * H).sum(1), 0)
        return mu, np.sqrt(
            c.logpred.var(0) + var[:, None] * np.array([0.08, 0.04]) ** 2
        )
    if cal == "none":
        return forecast(c, [], [], "")
    raise ValueError(cal)


def greedy(c, mu, r, cap):
    a, b = np.exp(mu).T
    ok = [i for i in r if b[i] <= cap]
    return (
        min(ok, key=lambda i: (a[i], b[i]))
        if ok
        else min(r, key=lambda i: (b[i], a[i]))
    )


def challenger(c, p, s, mu, std, cap, g):
    best = min((a for a, b in s if b <= cap), default=None)
    if best is None:
        return g
    a, b = np.exp(mu).T
    hurdle = min(a[g], best) if b[g] <= cap else best
    return min(
        (
            i
            for i in c.order
            if i not in p
            and b[i] > cap
            and np.exp(mu[i, 1] - 0.5 * std[i, 1]) <= cap
            and a[i] < hurdle
        ),
        key=lambda i: (a[i], b[i]),
        default=g,
    )


def ei(mu, sigma, cap, inc):
    # Independent marginal lognormal A/B. Feasibility-weighted expected gain.
    ma, mb = mu.T
    sa, sb = sigma.T
    prob = ndtr((np.log(cap) - mb) / sb)
    if inc is None:
        return prob
    z = (np.log(inc) - ma) / sa
    return prob * np.maximum(
        inc * ndtr(z) - np.exp(ma + 0.5 * sa**2) * ndtr(z - sa), 0.0
    )


@dataclass
class Trial:
    picks: list
    seen: list
    selected: object
    alarms: list
    alternative: object


def search(c, cap, observe, policy="both", cal="local", alarm=False, first="room"):
    if not np.isfinite(cap) or cap <= 0 or len(c.ids) < 5:
        raise ValueError("invalid cap or pool")
    p = []
    s = []
    alarms = []
    ss = np.ones(2)
    alt = None

    def ask(i, mu, sd):
        assert i not in p and len(p) < 5
        val = tuple(float(v) for v in observe(i))
        if len(val) != 2 or min(val) <= 0 or not np.isfinite(val).all():
            raise ValueError("invalid observation")
        ss[:] += ((np.log(val) - mu[i]) / sd[i]) ** 2
        p.append(i)
        s.append(val)
        alarms.append(np.sqrt(np.maximum(1, ss / (1 + len(p)))))

    for step in range(4):
        mu, sd = forecast(c, p, s, cal)
        sig = sd * (alarms[-1] if alarm and p else 1)
        r = [i for i in c.order if i not in p]
        j = greedy(c, mu, r, cap)
        if step == 0 and first == "room":
            j = c.anchor
        elif policy == "tuned" and step >= 2 and any(b <= cap for a, b in s):
            cost = mu[:, 0] + 12 * np.maximum(
                0, mu[:, 1] - 0.5 * sig[:, 1] - np.log(cap)
            )
            j = min(r, key=lambda i: cost[i])
        elif (
            policy in ("ei", "fork", "always_ei") or policy.startswith("gain")
        ) and step > 0:
            ordinary = j
            score = ei(mu, sig, cap, min((a for a, b in s if b <= cap), default=None))
            if score[r].max() > 1.0e-12:
                j = max(r, key=lambda i: score[i])
        if step == 3:
            alt = challenger(c, p, s, mu, sig, cap, j)
            if policy == "replace":
                j = alt
        ask(j, mu, sd)
    if policy == "fork" and ordinary != p[-1]:
        best = min((a for a, b in s if b <= cap), default=float("inf"))
        if np.exp(mu[ordinary, 0]) < best:
            mu, sd = forecast(c, p, s, cal)
            ask(ordinary, mu, sd)
    if policy.startswith("gain") or policy == "always_ei":
        mu, sd = forecast(c, p, s, cal)
        r = [i for i in c.order if i not in p]
        sig = sd * (alarms[-1] if alarm else 1)
        inc = min((a for a, b in s if b <= cap), default=None)
        score = ei(mu, sig, cap, inc)
        j = max(r, key=lambda i: score[i])
        if (
            policy == "always_ei"
            or inc is None
            or score[j] > float(policy[4:]) * inc / 100
        ):
            ask(j, mu, sd)
    if policy == "five" or (policy in ("both", "matched") and alt != p[-1]):
        mu, sd = forecast(c, p, s, cal)
        r = [i for i in c.order if i not in p]
        ask(alt if policy == "both" else greedy(c, mu, r, cap), mu, sd)
    win = min(
        (i for i, (_, b) in enumerate(s) if b <= cap),
        key=lambda i: s[i][0],
        default=None,
    )
    return Trial(p, s, None if win is None else p[win], alarms, alt)


def assess(c, t, y, cap):
    eligible = np.flatnonzero(y[:, 1] <= cap)
    best = min(eligible, key=lambda i: y[i, 0], default=None)
    extra = (
        100 * (y[t.selected, 0] / y[best, 0] - 1) if t.selected is not None else np.nan
    )
    return dict(
        best=c.ids[best] if best is not None else "",
        chosen=c.ids[t.selected] if t.selected is not None else "",
        extra=extra,
        queries=len(t.picks),
        passing=len(eligible),
        tested=" ".join(c.ids[i] for i in t.picks),
    )


def evaluate(cases, plans, tag):
    rows = []
    per = []
    for label, spec in plans.items():
        mode, n, pol, cal, alarm, first = spec
        for k in cases:
            c, _ = predict(k, mode, n)
            y = outcomes(k)
            base = y[c.anchor, 1]
            tmp = []
            for factor in range(100, 161):
                cap = base * (factor / 100)
                t = search(c, cap, lambda i: y[i], pol, cal, alarm, first)
                tmp.append(
                    dict(
                        plan=label, k=k, factor=factor, cap=cap, **assess(c, t, y, cap)
                    )
                )
            rows.extend(tmp)
            for lim in [160, 125]:
                u = tmp[: lim - 99]
                e = np.array([a["extra"] for a in u])
                ok = np.isfinite(e)
                per.append(
                    dict(
                        plan=label,
                        k=k,
                        limit=lim,
                        mean=np.nanmean(e),
                        exact=np.mean(e < 1.0e-8),
                        large=np.mean(e > 10),
                        worst=np.nanmax(e),
                        queries=np.mean([a["queries"] for a in u]),
                        failed=np.mean(~ok),
                    )
                )
    summary = []
    for lim in [160, 125]:
        for label in plans:
            r = [z for z in per if z["plan"] == label and z["limit"] == lim]
            summary.append(
                dict(
                    plan=label,
                    limit=lim,
                    **{
                        h: (max if h == "worst" else np.mean)([a[h] for a in r])
                        for h in [
                            "mean",
                            "exact",
                            "large",
                            "worst",
                            "queries",
                            "failed",
                        ]
                    },
                )
            )
    for name, r in [("paths", rows), ("walls", per), ("summary", summary)]:
        write(f"{tag}_{name}.csv", r)
    for z in summary[: len(plans)]:
        print(
            z["plan"],
            *(
                round(z[k], 4)
                for k in ["mean", "exact", "large", "worst", "queries", "failed"]
            ),
            flush=True,
        )
    return per


def spec(m, p="four", n=10, cal="local", alarm=False, first="room"):
    return (m, n, p, cal, alarm, first)


def attribution(cases, tag, levels):
    rows = []
    for k in cases:
        y = outcomes(k)
        idx = [0, 6, 12, 18, 23] if k <= 20 else list(range(24))
        truth = local(k, idx)
        for n in levels:
            for m in modes + ("frozen", "simple", "grid"):
                c, line = predict(k, m, n)
                rest = np.array([i for i in c.order if i != c.anchor])
                mu, _ = forecast(c, [c.anchor], y[[c.anchor]], "local")
                for side, s in enumerate("AB"):
                    row = dict(
                        k=k,
                        n=n,
                        mode=m,
                        side=s,
                        raw=np.mean(
                            np.abs(np.exp(c.mean[rest, side]) / y[rest, side] - 1)
                        ),
                        after=np.mean(
                            np.abs(np.exp(mu[rest, side]) / y[rest, side] - 1)
                        ),
                        tv="",
                        peak="",
                    )
                    if line is not None:
                        pred = line[idx, side]
                        t = truth[:, side]
                        row.update(
                            tv=np.mean(0.5 * abs(pred - t).sum(1)),
                            peak=np.mean(pred.argmax(1) == t.argmax(1)),
                        )
                    rows.append(row)
    write(tag + "_prediction.csv", rows)


if __name__ == "__main__":
    plans = {f"{m}_{n}": spec(m, n=n) for m in modes for n in [5, 10]}
    plans.update({m: spec(m) for m in ["simple", "simple75", "grid", "frozen"]})
    plans["tuned"] = spec("simple75", "tuned")
    attribution(dev, "dev", [5, 10])
    evaluate(dev, plans, "dev")
