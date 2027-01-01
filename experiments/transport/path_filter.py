"""Pair states (last two profiles) encode all local angle restrictions."""

from sheet import fan, vertices, mismatch
import numpy as np


def prune(coords, groups, K, flip, chart=None):
    # Exact marginal support for the angle and adjacent-change restrictions.
    state = {(i, j) for i in groups[0] for j in groups[1]}
    history = []
    for i in range(2, len(groups)):
        nxt = {
            j: (
                groups[i][
                    np.max(np.abs(coords[groups[i], 1:] - coords[j, 1:]), axis=1) <= 1
                ]
                if i < len(groups) - 1
                else groups[i]
            )
            for j in groups[i - 1]
        }
        triples = np.array([(a, b, c) for a, b in sorted(state) for c in nxt[b]], int)
        if not len(triples):
            return None
        ok = (
            mismatch(fan(vertices(coords[triples, 1:], chart, i - 1), flip), K + 1e-8)
            <= 0
        )
        layer = triples[ok]
        history.append(layer)
        state = set(map(tuple, layer[:, 1:]))
        if not state:
            return None
    live = set()
    for triples in reversed(history):
        prev = set()
        for a, b, c in triples:
            if (b, c) in state:
                live.update((a, b, c))
                prev.add((a, b))
        state = prev
    return np.array(sorted(live))
