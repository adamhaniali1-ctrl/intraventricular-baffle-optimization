"""Synthetic tests for ranking, gating, contour sampling, and the held-out policy."""

import torch, numpy as np
from judge import Judge, MODES, scores, choose, LIMIT, predict
from proposals import vectorize, make_pair
from fit_judge import fit
from fetch_orig import TRAIN


def example(rng, i):
    r = dict(
        meta=rng.random((2, 8)).astype("f"),
        arcs=rng.random((2, 64, 6)).astype("f"),
        weights=rng.uniform(0.2, 1.8, (2, 64)).astype("f"),
        valid=np.array([True, True]),
        errors=np.array([1.0, 5.0]),
        radius=8.0,
    )
    if i % 2:
        r["errors"] = r["errors"][::-1].copy()
    if i % 4 == 0:
        r.update(errors=np.full(2, np.nan), radius=np.nan)
    if i % 5 == 0:
        r["valid"][0] = False
        r["errors"][0] = np.nan
    return r


def run():
    rng = np.random.default_rng(711)
    data = {i: [example(rng, i)] for i in TRAIN[:12]}
    row = example(rng, 1)
    swapped = {k: v[::-1] for k, v in row.items() if k != "radius"}
    shifted = {
        k: (np.roll(x, 13, axis=1) if k in ("arcs", "weights") else x)
        for k, x in row.items()
    }
    for mode in MODES:
        m = fit(data, list(data), mode)
        a, b, c = scores(m, [row, swapped, shifted])
        assert np.allclose(a, b[::-1], atol=1e-6)
        assert np.allclose(a, c, atol=1e-6)
        assert np.isfinite(a).all()
        assert sum(p.numel() for p in m.parameters()) == 41
    assert choose([0.9, 0.7], "unstable_localization")[0] is None
    assert choose([0.2, 0.1], "")[0] is None
    assert choose([-1.0, -1.0], "")[1] == "no_trace"
    assert choose([0.8, 0.6], "")[0] == "anchor"
    assert choose([0.5, 0.85], "")[0] == "local"
    assert choose([0.8, 0.8], "")[0] == "local"
    assert choose([-1.0, LIMIT + 0.01], "")[0] == "local"
    empty = vectorize(dict(items={}))
    assert not empty["valid"].any()
    assert scores(m, [empty]).max() < 0
    assert (
        make_pair(None, None, None, None, None, (70, 0.9, 100), [])["gate"]
        == "no_local_contact"
    )
    assert choose([0.8, -1.0], "weak_localization")[0] is None
    print(
        "Passed score symmetry, angular order, control fits, missing data and rejection tests"
    )


if __name__ == "__main__":
    run()
