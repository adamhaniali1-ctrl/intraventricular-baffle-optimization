"""Frozen Stage 7 research selector. Accepts normalized local maps, never full images."""

from pathlib import Path
from dataclasses import dataclass
import sys, numpy as np
from policy import Candidates, estimate

ROOT = Path(__file__).resolve().parent


def prepare(ids, wall, gaps, inlet):
    """Use 112x112 maps in the Stage 7 local frame and a common Boolean A inlet."""
    sys.path.insert(0, str(ROOT / "s4"))
    from geometry import encode, batch
    from signals import setup, solve
    from model import BaffleGraph, torch

    if len(ids) < 5 or len(ids) != len(gaps):
        raise ValueError("need at least five named candidates")
    maps = [
        (np.asarray(wall), np.asarray(h), np.asarray(inlet, dtype=bool)) for h in gaps
    ]
    X = batch([encode(*v) for v in maps])
    room = np.array([84 - h.sum(0).max() / 8 for w, h, i in maps])
    logR = []
    for v in maps:
        t, _, b = setup(*v)
        logR.append(np.log(solve(6.0 - t, b)[0]))
    scale = np.load(ROOT / "gridfit7.npy")
    grid = np.polyval(scale, logR)
    preds = []
    for seed in [27, 43, 71]:
        model = BaffleGraph()
        model.load_state_dict(
            torch.load(
                ROOT / f"weights7/centered_{seed}.pt",
                weights_only=True,
                map_location="cpu",
            )
        )
        with torch.no_grad():
            p = model.eval()(*X).numpy().astype(float)
        p[:, 1] = 0.75 * p[:, 1] + 0.25 * grid
        preds.append(p)
    return Candidates(list(ids), room, np.stack(preds), X[-1].numpy().astype(float))


@dataclass
class Result:
    selected: object
    tested: list
    measurements: list
    fourth_options: tuple


def select(c, cap, observe, allow_extra=True):
    """Pass an absolute positive B limit, then a callable from index to (A,B)."""
    if not np.isfinite(cap) or cap <= 0 or len(c.ids) < 5:
        raise ValueError("invalid limit or pool")
    p = []
    s = []

    def ask(j):
        assert j not in p
        pair = tuple(float(v) for v in observe(j))
        if len(pair) != 2 or not np.isfinite(pair).all() or min(pair) <= 0:
            raise ValueError("invalid paired result")
        p.append(j)
        s.append(pair)

    ask(c.anchor)
    for n in (2, 3, 4):
        mu, seed = estimate(c, p, s, True)
        a, b = np.exp(mu).T
        remaining = [i for i in c.order if i not in p]
        eligible = [i for i in remaining if b[i] <= cap]
        byA = lambda i: (a[i], b[i])
        g = (
            min(eligible, key=byA)
            if eligible
            else min(remaining, key=lambda i: (b[i], a[i]))
        )
        if n == 4:
            alt = g
            inc = min((x for x, z in s if z <= cap), default=None)
            if inc is not None and allow_extra:
                errors = np.log(s) - c.mean[p]
                weights = 1 / (c.d2[:, p] + 0.04)
                weights /= weights.sum(1, keepdims=True)
                spread = np.maximum(weights @ (errors**2) - (weights @ errors) ** 2, 0)
                lower = b * np.exp(-0.5 * np.sqrt(seed**2 + spread)[:, 1])
                target = min(inc, a[g]) if eligible else inc
                challengers = [
                    i for i in remaining if lower[i] <= cap < b[i] and a[i] < target
                ]
                if challengers:
                    alt = min(challengers, key=byA)
        ask(g)
    if alt != g:
        ask(alt)
    win = min(
        [i for i, (_, b) in enumerate(s) if b <= cap],
        key=lambda i: s[i][0],
        default=None,
    )
    return Result(
        c.ids[p[win]] if win is not None else None,
        [c.ids[i] for i in p],
        s,
        (c.ids[g], c.ids[alt]),
    )
