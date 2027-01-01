from routes65 import *


def ends(task):
    j, taper = task
    k = "000"
    arr = railset(k)
    p = arr[0]
    arr[0] = (p[0], p[1], j, p[3], p[4])
    for D in [4, 8]:
        x, y, f, r, z, d = design(k, 0, sources[k], D, taper=taper)
        U, m = common([x, y], f, r, steps=30)
        w = levels(y, U[1], f)[0]
        print(
            j,
            taper,
            D,
            round(m[1], 4),
            x[f[np.argmax(w)]].mean(0)[:2].round(2),
            flush=True,
        )


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(ends, product([110, 112], [1.6, 2.5, 4])))
