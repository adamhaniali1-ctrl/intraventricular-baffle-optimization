"""Keep both locating networks blind to each training example for the selector."""

from pathlib import Path
from folds import split
from fetch_orig import TRAIN, TEST
from fit_auto import fit
import sys


def run(base, j):
    exclude = split()[j]
    ids = [i for i in TRAIN if i not in exclude and (base / f"{i}.npz").exists()]
    assert set(ids).isdisjoint(TEST + exclude) and len(ids) in (17, 18)
    print(j, ids, flush=True)
    fit(base, f"folds_cache/fine_{j}.pt", 850, ids, True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
