"""Full MRI to a proposed planar rim and separate uncertainty diagnostics. Research only."""

from pathlib import Path
import json, argparse
import numpy as np
from automatic import calculate, load_locator
from scan import load_scan
from robustness import probe
from uncertainty import describe


def analyze(V, A, mode="fine", experimental_height=False):
    if mode not in ("fine", "paired_control", "paired_agree"):
        raise ValueError("Unknown model")
    model = load_locator(mode)
    out, d = calculate(V, A, (load_locator("coarse"), model))
    out.update(
        locator=mode, location_stress=None, conditional_shape=None, clinical_use=False
    )
    if out["status"] != "candidate":
        return out
    _, stress = probe(V, A, d["center"], out["search_width_mm"], model)
    out["location_stress"] = stress
    loop = np.asarray(out["loop_ras_mm"])
    out["conditional_shape"] = describe(d["inputs"], loop)
    if experimental_height:
        from curved import experimental

        q = experimental(V, A, d["chart"], loop)
        out["experimental_only_curved_ras_mm"] = None if q is None else q.tolist()
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mri", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument(
        "--locator", choices=["fine", "paired_control", "paired_agree"], default="fine"
    )
    cli.add_argument("--experimental-height", action="store_true")
    args = cli.parse_args()
    out = analyze(
        *load_scan(args.mri),
        mode=args.locator,
        experimental_height=args.experimental_height
    )
    message = json.dumps(out, indent=2, allow_nan=False)
    with args.output.open("x") as f:
        f.write(message + "\n")
    print(out["status"], "Research only. Review required.")
