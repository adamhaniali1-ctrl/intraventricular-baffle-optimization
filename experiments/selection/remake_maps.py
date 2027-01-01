"""Recreate exact wall and gap arrays from recorded, outcome-independent recipes."""

from pathlib import Path
import os, sys

root = Path(__file__).resolve().parent
os.chdir(root / "source")
sys.path.insert(0, str(root / "source"))
from build7 import *


def regenerate(label, key):
    file = Path("maps" + label) / (key + ".npz")
    if file.exists():
        return
    file.parent.mkdir(exist_ok=True)
    w = np.load("walls" + label + ".npz")[key]
    v, _ = wall(field(w), 8)
    gaps = []
    for item in rows("designs" + label):
        if item["case"] != key:
            continue
        r = next(
            r
            for r in rows(item["pool"])
            if r["study"] == item["base"] and r["design"] == item["template"]
        )
        _, _, _, _, z, _ = design(
            r["study"],
            int(r["rail"]),
            r["source"],
            8,
            float(r["amplitude"]),
            float(r["taper"]),
        )
        z = z * (1 + float(item["tilt"]) * np.sin((v[:, 0] - 3) * np.pi / 8))
        assert np.isfinite(z).all() and len(gaps) == int(item["slot"])
        if hashlib.sha256(z.tobytes()).hexdigest() != item["sha256"]:
            print("Check numerical drift on this platform:", key, item["slot"])
        gaps.append(z)
    assert len(gaps) == 24
    np.savez_compressed(file, wall=v, gap=gaps, inlet=port())


if __name__ == "__main__":
    for label in ("7", "8", "_final", "_rep"):
        for key in np.load("walls" + label + ".npz").files:
            regenerate(label, key)
