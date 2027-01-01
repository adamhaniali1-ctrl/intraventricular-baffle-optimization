"""Re-sample the scan, including tissue outside the default window."""

import numpy as np
from automatic import contact, SHIFTS


def probe(V, A, c, w, model):
    windows = [contact(V, A, c + v * (w / 12), w, model)[0] for v in SHIFTS]
    anchor = windows[0]
    changes = [
        (
            None
            if anchor is None or r is None
            else float(np.linalg.norm(r["c"] - anchor["c"]))
        )
        for r in windows[1:]
    ]
    complete = None not in changes
    return anchor, dict(
        window_step_mm=w / 12,
        usable_locations=sum(r is not None for r in windows),
        shift_order=["+R", "+A", "+S", "-R", "-A", "-S"],
        movement_mm=changes,
        max_movement_mm=max(changes) if complete else None,
    )
