from routes65 import *


def multi(key):
    n = 0
    for D in [4, 8]:
        x, y, f, r, z, d = design(
            key, n, sources[key], D, taper=2.5 if key == "000" else 1
        )
        shapes = [x + s * (y - x) for s in [0, 0.1, 0.25, 0.5, 0.75, 1]]
        U, m = common(shapes, f, r, steps=42)
        vals = np.max([metrics(X, u, f, r) for X, u in zip(shapes, U)], 0)
        print(
            key,
            D,
            vals.round(5),
            m[0],
            "min out",
            np.round(
                z[(abs(x[:, 0] - 11) <= 1.5) & (abs(x[:, 1] - 7) <= 1.5)].min(), 2
            ),
            flush=True,
        )


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(multi, studies))
