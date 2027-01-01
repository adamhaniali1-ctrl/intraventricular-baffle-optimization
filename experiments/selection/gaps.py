from prepare import *
from signals import setup, solve


def compute(group):
    name = {
        "original": "s4/source/S1_geometry.npz",
        "new": "maps.npz",
        "freshB": "mapsB.npz",
        "freshC": "mapsC.npz",
        "freshD": "mapsD.npz",
    }[group]
    d = load_geometry(name)
    z = []
    for i in range(len(d["ids"])):
        wall, h, inlet = get_maps(d, i)
        t, a, b = setup(wall, h, inlet)
        rb, _ = solve(6 - t, b)
        # integrated resistance across stations
        r = 1 / ((6 - h) ** 3).sum(0)
        z.append(
            [
                np.log(rb),
                np.log(r.mean()),
                np.log(84 / (84 - h.sum(0).max() / 8)),
                np.log(1 / (6 - h).mean() ** 3),
            ]
        )
    np.save(group + "_gap.npy", np.array(z))


if __name__ == "__main__":
    compute(sys.argv[1])
