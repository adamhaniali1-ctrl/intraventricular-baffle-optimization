from summary65 import *


def main():
    g = rows("freshD")
    P = {}
    ids = []
    height = []
    for a in g:
        k = a["study"]
        n = int(a["rail"])
        j = a["source"]
        x, y, f, seam, z, d = design(
            k, n, j, 8, float(a["amplitude"]), float(a["taper"])
        )
        v, tri = wall(field(k), 8)
        assert np.allclose(v[:, 2], x[:, 2] - z)
        P.update(xy=v[:, :2])
        P["wall_" + k] = v[:, 2]
        P["inlet_" + k] = mapped(k)[0]
        ids.append(k + "|" + a["design"])
        height.append(z)
    np.savez_compressed("../mapsD.npz", **P, ids=np.array(ids), gap=np.stack(height))


if __name__ == "__main__":
    main()
