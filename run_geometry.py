"""Exercise the graph cut, 15-station fit and flattening on an analytic wall."""
import argparse
from collections import Counter
from pathlib import Path
import sys

import numpy as np

# The generator uses local imports to support its original standalone scripts.
sys.path.insert(0, str(Path(__file__).resolve().parent / "research/generator/base"))
from unmix import Chamber
from project import paths
from surface import wall
from geometry import assess


def run(shape="bowl"):
    chamber = Chamber(shape)
    seeds, log = chamber.propose()
    if not seeds:
        raise RuntimeError(f"No connected routes for {shape}")
    names, masks = zip(*seeds)
    plans, _ = paths(chamber, np.stack(masks), names)
    vertices, triangles = wall(chamber.chart)
    results = [assess(plan, vertices, triangles, chamber) for plan in plans]
    assert len(plans) and plans.shape[1:] == (15, 3)
    assert np.isfinite(plans).all()
    assert all(step["soft_after"] <= step["soft_before"] + 1e-4 for step in log)
    print(f"{shape}: {len(log)} updates, {len(masks)} partitions, {len(plans)} distinct plans")
    print("First geometry check to fail (ok = passed all geometry checks)")
    for status, count in sorted(Counter(r["status"] for r in results).items()):
        print(f"  {status:18} {count:4d}")
    return plans, results


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable mesh assertions.")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("shape", choices=("bowl", "plane", "wave", "saddle"), default="bowl", nargs="?")
    run(cli.parse_args().shape)
