"""Quantify whether the learned probes concentrate in a direction."""

import numpy as np, csv
from predict_direct import model, SEEDS


def run():
    g = np.indices((3, 3, 3)).reshape(3, -1).T - 1
    with open("kernel_check.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "model seed filter centroid_separation_cells tv_vs_reflection effective_lv_cells effective_rv_cells".split()
        )
        for name in ("free", "opposed"):
            for seed in SEEDS:
                prob = model(name, seed).probes().detach().numpy().reshape(8, -1)
                for j in range(4):
                    a, b = prob[j], prob[j + 4]
                    w.writerow(
                        [
                            name,
                            seed,
                            j,
                            np.linalg.norm((a - b) @ g),
                            0.5 * np.sum(abs(a - b[::-1])),
                            1 / (a @ a),
                            1 / (b @ b),
                        ]
                    )


if __name__ == "__main__":
    run()
