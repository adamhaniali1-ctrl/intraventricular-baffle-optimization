"""Checks on reduced sensitivity, reference alignment and seed dependence."""

from sweep import *
from edit import PatchEdit, transport_delta, VARIANTS
from model import BaffleGraph
from signals import *
from train_edit import refs


def check():
    g, Z, _ = data()
    torch.set_num_threads(1)
    rng = np.random.default_rng(54)
    d = load_geometry()
    derivative = []
    for j in [0, 34, 68, 101]:
        h, a, b = setup(*get_maps(d, j))
        v = rng.uniform(-1, 1, h.shape)

        def shift(q):
            e = np.exp(v * q)
            return h * e / (1 + (e - 1) * h / 6)

        f = fields(h, a, b)[1]
        ana = 3 * np.array([(-v * f[2]).sum(), (v * f[3]).sum()])
        eps = 1.0e-4
        num = (fields(shift(eps), a, b)[0] - fields(shift(-eps), a, b)[0]) / (2 * eps)
        assert abs(ana - num).max() < 1.0e-6
        derivative.append(dict(id=d["ids"][j], max_abs=float(abs(ana - num).max())))
    write("derivative", derivative)
    y = np.log([[float(r["A"]), float(r["B"])] for r in g])
    mask = Z[1]
    raw = Z[4]
    V = Z[2]
    assert np.isfinite(raw.numpy()).all()
    torch.testing.assert_close(raw[:, :2].sum((2, 3)), torch.ones(204, 2))
    rr = refs(g)
    test = transport_delta(V[:102], V[rr], raw[:102], raw[rr], "edit")
    assert torch.allclose(test[:, 0], -test[:, 1].transpose(1, 2))
    assert test[rr].abs().max() == 0
    net = PatchEdit()
    for r in ["stage3", "centered"]:
        net.set_baseline([1, 1], [0, 0])
        with torch.no_grad():
            assert torch.allclose(
                BaffleGraph.forward(net, *Z[:4]),
                net(*Z, "centered", np.r_[rr, rr + 102]),
            )
    with open("decisions.csv") as f:
        cases = list(csv.DictReader(f))
    assert len(cases) == (16 * 4 + 5) * 2 * 15
    for a in cases:
        ids = a["picks"].split()
        assert len(ids) == 4 and len(set(ids)) == 4
        q = [row for row in g if row["study"] == a["study"]]
        cap = float(q[0]["cap"]) * float(a["factor"])
        qual = [row for row in q if float(row["B"]) <= cap]
        test = [r for r in qual if r["design"] in ids]
        assert len(qual) == int(a["n"]) and int(bool(test)) == int(a["hit"])
        if test:
            best = lambda v: min(float(r["A"]) for r in v)
            assert abs(float(a["extra"]) - 100 * (best(test) / best(qual) - 1)) < 1.0e-8
    print(
        "Finite differences, signed transfer, Stage 3 identity and",
        len(cases),
        "decision rows verified.",
    )


if __name__ == "__main__":
    check()
