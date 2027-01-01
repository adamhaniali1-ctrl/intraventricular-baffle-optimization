from routes65 import *


def hi(k):
    for D in [4, 8]:
        n = 0
        x, y, f, r, z, d = design(k, n, sources[k], D)
        p = railset(k)[n]
        U, m = common([x, y], f, r, steps=26)
        a, b = levels(y, U[1], f)
        print(
            k,
            D,
            "max",
            np.round([m[1], a.max(), m[2], m[3]], 3),
            "bad",
            np.sum(a > 1.08),
            "where",
            x[f[np.argsort(-a)[:3]]].mean(1)[:, :2].round(2).tolist(),
            flush=True,
        )
        if D == 4:
            print(k, p[1], p[2], p[3][::8], p[4][::8], flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(hi, studies))
