"""Stage 5 selector. Only predictions, pre-simulation geometry, and revealed measurements enter."""

import numpy as np
from dataclasses import dataclass
from functools import lru_cache


@dataclass
class Candidates:
    ids: list
    room: np.ndarray
    logpred: np.ndarray  # model, design, A/B
    geom: np.ndarray  # log geometry proxies

    def __post_init__(self):
        n = len(self.ids)
        assert len(set(self.ids)) == n and self.logpred.shape[1:] == (n, 2)
        assert self.room.shape == (n,) and self.geom.shape == (n, 2)
        assert np.isfinite(self.logpred).all() and np.isfinite(self.geom).all()
        self.order = sorted(range(n), key=lambda j: (-self.room[j], self.ids[j]))
        self.anchor = self.order[0]
        self.mean = self.logpred.mean(0)
        q = np.column_stack([self.mean, self.geom])
        q = (q - q.mean(0)) / np.maximum(q.std(0), 1e-6)
        self.d2 = ((q[:, None] - q[None, :]) ** 2).mean(-1)


Z = np.arange(-2.0, 3.0)
MASS = np.array([1.0, 4.0, 6.0, 4.0, 1.0]) / 16


def estimate(c, picks, observed, local, scale=1.0):
    # Borrow residuals from similar tested designs. No model retraining.
    p = np.asarray(picks)
    measured = np.log(np.asarray(observed))
    if not local:
        p = p[:1]
        measured = measured[:1]
    w = 1 / (c.d2[:, p] + 0.04)
    w /= w.sum(1, keepdims=True)
    individual = c.logpred + np.einsum(
        "ij,mjk->mik", w, measured[None] - c.logpred[:, p]
    )
    mu = individual.mean(0)
    sigma = scale * np.sqrt(individual.var(0) + np.array([0.08, 0.04]) ** 2)
    return mu, sigma


def rank(c, picks, observed, cap, method="adaptive", scale=1.0):
    if not picks:
        return c.anchor, [], None
    if method == "room":
        return c.order[len(picks)], [], None
    remaining = [i for i in c.order if i not in picks]
    mu, sigma = estimate(c, picks, observed, method in ("greedy", "adaptive"), scale)
    estimate_AB = np.exp(mu)

    def key(j):
        a, b = estimate_AB[j]
        return (0, a, b) if b <= cap else (1, b, a)

    if method in ("static", "greedy"):
        chosen = min(remaining, key=key)
        return chosen, estimate_AB[:, 1], estimate_AB[chosen]
    assert method in ("gain", "adaptive")
    # In gain mode only the first outcome affects the predicted drops.
    scenario = mu[:, :, None] + sigma[:, :, None] * Z
    levels = np.exp(scenario[:, 1])
    ok = levels <= cap
    scores = (ok * MASS).sum(-1)
    qualified = [a for a, b in observed if b <= cap]
    if qualified:
        improvement = np.maximum(np.log(min(qualified)) - scenario[:, 0], 0)
        scores *= np.sum(improvement * MASS, axis=1)
    if max(scores[remaining]) > 0:
        chosen = min(remaining, key=lambda j: (-scores[j], mu[j, 1], mu[j, 0]))
    else:
        chosen = min(remaining, key=key)
    # Supply breakpoints to the offline evaluator only.
    return chosen, levels.ravel(), estimate_AB[chosen]


def run(c, cap, observe, method="adaptive", budget=4, scale=1.0):
    if cap <= 0 or not np.isfinite(cap) or not 1 <= budget <= len(c.ids):
        raise ValueError("invalid budget or cap")
    picks = []
    seen = []
    details = []
    for i in range(budget):
        j, _, mu = rank(c, picks, seen, cap, method, scale)
        assert j not in picks
        a, b = observe(j)
        if not (np.isfinite([a, b]).all() and min(a, b) > 0):
            raise ValueError("invalid simulation return")
        picks.append(j)
        seen.append((a, b))
        details.append(mu)
    viable = [i for i, (a, b) in enumerate(seen) if b <= cap]
    return (
        picks,
        seen,
        details,
        picks[min(viable, key=lambda i: seen[i][0])] if viable else None,
    )
