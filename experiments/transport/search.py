import json, numpy as np
from pathlib import Path
from arches import build
from scipy.ndimage import map_coordinates


def field(key):
    if key == "bowl":
        return lambda x, y: 0.044 * (x - 7) ** 2 + 0.052 * (y - 7) ** 2
    if key == "saddle":
        return lambda x, y: 0.055 * (x - 7) ** 2 - 0.05 * (y - 7) ** 2
    if key == "wave":
        return lambda x, y: 1.25 * np.sin(x * 0.56 + y * 0.19) + 0.025 * (y - 7) ** 2
    if key == "plane":
        return lambda x, y: 0 * x
    w = np.load("tiles/" + key + ".npz")["w"]
    return lambda x, y: map_coordinates(
        w, np.array([x, y]) * 8, order=1, mode="nearest"
    )


keys = ["plane", "bowl", "saddle", "wave", "000", "025", "034", "035"]
if __name__ == "__main__":
    Path("proposals").mkdir(exist_ok=True)
    for key in keys:
        old = []
        chart = field(key)
        for j in range(3):
            d = build(
                "guard",
                threshold=1.08,
                chart=chart,
                pathfilter=True,
                avoid=old,
                limit=40,
            )
            with open("proposals/" + key + str(j) + ".json", "w") as f:
                json.dump(d, f)
            print(
                key,
                j,
                d["status"],
                d.get("score"),
                d.get("seconds"),
                d.get("failed"),
                flush=True,
            )
            if d["status"] != "solved":
                break
            old.append(d["history"][-1]["strips"])
        assert (
            build("blocked", chart=chart, threshold=1.08)["status"] == "empty strip set"
        )
