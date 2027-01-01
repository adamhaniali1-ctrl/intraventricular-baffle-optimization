"""Bounded neural plane correction from VSD-RimNet 4.0."""

from plane import single, observe, radial_sections, transform
from engine import net
from controlled import constrained


def half_step(V, A, rough, seed):
    """Production path for the frozen research prototype. No sector or gradient calls."""
    im, ok = radial_sections(V, A, rough)
    if im is None:
        return rough, "review", 0.0
    fit = single(observe(im, net("vote", seed)), ok, True)
    b, state = constrained(fit, None, rough, A, ok, False)
    if state != "apply":
        return rough, state, 0.0
    return transform(rough, 0.5 * b), state, 0.5
