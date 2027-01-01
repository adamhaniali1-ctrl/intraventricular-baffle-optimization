from folds import split
from fit_direct import fit
from fetch_orig import TRAIN
from pathlib import Path
import sys

if __name__ == "__main__":
    j = int(sys.argv[4])
    ids = sorted(set(TRAIN) - set(split()[j]))
    for name in ["opposed", "plain", "free"]:
        fit(*map(Path, sys.argv[1:4]), name, 752, ids, prefix=f"folds_cache/f{j}_")
