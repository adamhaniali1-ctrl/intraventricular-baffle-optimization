from rim6 import *

for k in studies:
    q = mapped(k)
    print(k, " |x|min", np.min(q[:, :, 0] - abs(q[:, :, 2])))
    for i, t in enumerate(q):
        if k == "034" and i in [18, 20, 21]:
            x, y, z = knots(t).T
            for j in range(8):
                a = (x >= j) & (x <= j + 1)
                if a.any():
                    print(
                        i,
                        j,
                        np.round(
                            [
                                (x - abs(z)).min(),
                                (y - abs(z))[a].min(),
                                (y + abs(z))[a].max(),
                            ],
                            2,
                        ),
                    )
    raw = np.load("tiles/" + k + ".npz")["raw"]
    sm = np.load("tiles/" + k + ".npz")["w"]
    print(
        "delta",
        [
            np.round(np.percentile(np.hypot(*np.gradient(w, 0.125)), [50, 98, 100]), 3)
            for w in [sm, raw, raw - sm]
        ],
    )
    print("raw outline", np.round((raw - sm)[0, ::4], 2))
