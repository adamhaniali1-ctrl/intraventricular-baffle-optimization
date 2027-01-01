"""Frozen predictions. Reads geometry and original Stage 1 training data only."""

from fit7 import *
from geometry import encode, batch, x, y, inside
from signals import setup, fields


def make():
    g, z, target = training()
    ref = np.load("s4/graph.npz")["r"][: len(g)].astype(float)
    slope, intercept = calibrate(z[3], target)
    designs = list(csv.DictReader(open("source/designs8.csv")))
    examples = []
    rs = []
    room = []
    for k in sorted({r["case"] for r in designs}):
        d = np.load("source/maps8/" + k + ".npz")
        H = lambda z: z[-(112**2) :].reshape(112, 112)
        for j, h in enumerate(d["gap"]):
            raw = (H(d["wall"][:, 2]), H(h), inside(x, y, d["inlet"][:, :2]))
            examples.append(encode(*raw))
            rs.append(fields(*setup(*raw))[0])
            room.append(84 - raw[1].sum(0).max() / 8)
            r = designs[len(room) - 1]
            assert (
                r["case"] == k
                and int(r["slot"]) == j
                and abs(room[-1] - float(r["room"])) < 1e-7
            )
    inputs = batch(examples)
    geom = inputs[-1].numpy().astype(float)
    grid = np.stack(
        [
            np.polyval(
                np.polyfit(ref[:, i], target[:, i].numpy(), 1), np.stack(rs)[:, i]
            )
            for i in range(2)
        ],
        axis=1,
    )
    simple = geom * slope.numpy() + intercept.numpy()

    def blend(p, weight=0.25):
        q = p.copy()
        q[..., 1] = p[..., 1] * (1 - weight) + weight * grid[:, 1]
        return q

    out = dict(
        room=room,
        geom=geom,
        grid=grid[None],
        simple=simple[None],
        simple75=blend(simple)[None],
        gridB=blend(simple, 1.0)[None],
    )
    for mode in ["centered", "unlinked", "absolute"]:
        preds = []
        for seed in seeds:
            net = BaffleGraph()
            net.load_state_dict(
                torch.load(
                    f"weights7/{mode}_{seed}.pt", weights_only=True, map_location="cpu"
                )
            )
            with torch.no_grad():
                preds.append(
                    net(*inputs, linked=mode != "unlinked").numpy().astype(float)
                )
        out[mode] = blend(np.stack(preds))
        if mode == "centered":
            out["no_grid"] = np.stack(preds)
    assert all(np.isfinite(a).all() for a in out.values())
    np.savez_compressed("prior7b.npz", **out)


if __name__ == "__main__":
    make()
