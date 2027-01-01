from selector7 import *
import compare7 as a, compare7b as b
import torch

torch.set_num_threads(1)


def setup_grid():
    from fit7 import training

    _, _, y = training()
    ref = np.load(ROOT / "s4/graph.npz")["r"][: len(y)].astype(float)
    np.save(ROOT / "gridfit7.npy", np.polyfit(ref[:, 1], y[:, 1].numpy(), 1))


def check():
    from geometry import x, y, inside

    count = 0
    for lib, num in [(a, 7), (b, 8)]:
        for k in lib.cases:
            c, Y, base = lib.get(k, "centered")
            data = np.load("source/maps%d/%s.npz" % (num, k))
            togrid = lambda z: z[-(112**2) :].reshape(112, 112)
            v = prepare(
                c.ids,
                togrid(data["wall"][:, 2]),
                [togrid(g) for g in data["gap"]],
                inside(x, y, data["inlet"][:, :2]),
            )
            np.testing.assert_allclose(v.logpred, c.logpred, atol=1.0e-5)
            for pct in range(100, 161):
                cap = base * (pct / 100.0)
                for extra in [False, True]:
                    r = select(v, cap, lambda j: Y[j], extra)
                    p, w = lib.choose(
                        c, cap, lambda j: Y[j], "both" if extra else "full"
                    )
                    assert r.selected == c.ids[w] and r.tested == [
                        c.ids[i] for i in p
                    ], (k, pct, extra)
                    count += 1
            assert select(v, base * 0.01, lambda i: Y[i]).selected is None
    print(
        count,
        "selector replays reproduced from geometry and weights, plus 20 abstention tests",
    )


if __name__ == "__main__":
    setup_grid()
    check()
