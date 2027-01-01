from pathlib import Path
from fetch_orig import TRAIN
from fit_auto import fit
import numpy as np, sys


def split():
    shuffled = np.random.default_rng(110731).permutation(TRAIN)
    return [sorted(map(int, s)) for s in np.array_split(shuffled, 3)]


if __name__ == "__main__":
    base = Path(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(exist_ok=True)
    for j, exclude in enumerate(split()):
        if sys.argv[3:] and str(j) not in sys.argv[3:]:
            continue
        print("fold", j, "exclude", exclude, flush=True)
        fit(
            base,
            out / f"coarse_{j}.pt",
            720,
            [k for k in TRAIN if k not in exclude],
            False,
        )
