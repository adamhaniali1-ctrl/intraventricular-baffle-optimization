"""Selection only. Unseen target arrays never enter this module."""

import numpy as np
import policy, sweep5 as sw

legacy = policy.rank


def forecast(c, picks, seen):
    mu, s = policy.estimate(c, picks, seen, True)
    raw = np.log(seen) - c.mean[picks]
    w = 1 / (c.d2[:, picks] + 0.04)
    w /= w.sum(1, keepdims=True)
    spread = np.maximum(w @ (raw**2) - (w @ raw) ** 2, 0)
    # Scales are candidate-specific. At one observation only seed disagreement and floors enter.
    return mu, s, np.sqrt(s**2 + spread)


def rank6(c, picks, seen, cap, method="greedy", scale=1.0):
    if not picks or not method.startswith("try"):
        return legacy(c, picks, seen, cap, method, scale)
    start, margin, kind = method[3:].split("_")
    if len(picks) + 1 < int(start) or min(b for a, b in seen) > cap:
        # Provide all potential split points even if the midpoint has no feasible incumbent.
        if len(picks) + 1 < int(start):
            return legacy(c, picks, seen, cap, "greedy")
    mu, s, t = forecast(c, picks, seen)
    a, b = np.exp(mu).T
    width = {"flat": np.ones_like(b) * 0.04, "seed": s[:, 1], "local": t[:, 1]}[kind]
    optimistic = b * np.exp(-scale * width)
    edges = np.r_[b, optimistic]
    allowed = [i for i in c.order if i not in picks]
    eligible = [i for i in allowed if b[i] <= cap]
    choose = lambda L: min(L, key=lambda i: (a[i], b[i]))
    j = choose(eligible) if eligible else min(allowed, key=lambda i: (b[i], a[i]))
    incumbent = min((x for x, z in seen if z <= cap), default=None)
    if incumbent is not None:
        hurdle = min(incumbent, a[j]) if eligible else incumbent
        challengers = [
            i
            for i in allowed
            if optimistic[i] <= cap < b[i] and a[i] * (1 + float(margin) / 100) < hurdle
        ]
        if challengers:
            j = choose(challengers)
    return j, edges, [a[j], b[j]]


sw.rank = policy.rank = rank6


def soft(c, picks, seen, cap, method="greedy", scale=1.0):
    if not method.startswith("soft"):
        return rank6(c, picks, seen, cap, method, scale)
    if len(picks) + 1 < int(method[4]):
        return legacy(c, picks, seen, cap, "greedy")
    mu, _, t = forecast(c, picks, seen)
    # Over the cap, log cost rises with log overrun. Below, cost is flat.
    a, b = mu.T.copy()
    if method.endswith("u"):
        b = b - 0.5 * t[:, 1]
    r = np.array([j for j in c.order if j not in picks])
    v = r[np.argsort(b[r])]
    left = np.minimum.accumulate(a[v])
    right = np.minimum.accumulate((a[v] + scale * b[v])[::-1])[::-1]
    crosses = (right[1:] - left[:-1]) / scale
    valid = (b[v][:-1] < crosses) & (crosses < b[v][1:])
    edges = np.exp(np.r_[b[r], mu[r, 1], crosses[valid]])
    if min(z for x, z in seen) > cap:
        j = legacy(c, picks, seen, cap, "greedy")[0]
    else:
        j = int(r[np.argmin(a[r] + scale * np.maximum(b[r] - np.log(cap), 0))])
    return j, edges, np.exp(mu[j])


sw.rank = policy.rank = soft


def reserve(c, picks, seen, cap, method="greedy", scale=1.0):
    if not method.startswith("reserve"):
        return soft(c, picks, seen, cap, method, scale)
    if len(picks) < 3:
        return legacy(c, picks, seen, cap, "greedy")
    mu, s, t = forecast(c, picks, seen)
    a, b = np.exp(mu).T
    r = np.array([i for i in c.order if i not in picks])
    # A small overshoot is worth exploring. Allow a larger overshoot only for substantial benefits.
    factor = float(method[7:]) / 100

    def band(x):
        gain = np.maximum(np.log(x / a), 0)
        return np.maximum(0.5, np.minimum(2.5, gain / factor))

    trial = b * np.exp(-scale * t[:, 1] * np.asarray([band(x) for x, z in seen]))
    edges = np.r_[b, trial.ravel()]
    inc = min(
        (i for i, (_, z) in enumerate(seen) if z <= cap),
        key=lambda i: seen[i][0],
        default=None,
    )
    j = legacy(c, picks, seen, cap, "greedy")[0]
    if inc is not None:
        cand = r[(trial[inc, r] <= cap) & (a[r] < seen[inc][0])]
        if len(cand):
            j = int(cand[np.argmin(a[cand])])
    return j, edges, np.exp(mu[j])


sw.rank = policy.rank = reserve
