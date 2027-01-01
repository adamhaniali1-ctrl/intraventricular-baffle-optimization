import sys, json

sys.path.insert(0, "s4")
from geometry import *
from model import BaffleGraph
from sweep5 import read

torch.set_num_threads(1)


def make(group):
    old = read("s4/source/S1_targets.csv")
    candidates = old if group == "original" else read("source/" + group + ".csv")
    keys = ("000", "025", "035")
    d = load_geometry(
        "s4/source/S1_geometry.npz"
        if group == "original"
        else (
            "maps.npz"
            if group == "new"
            else (
                "mapsC.npz"
                if group == "freshC"
                else ("mapsD.npz" if group == "freshD" else "mapsB.npz")
            )
        )
    )
    assert [a["study"] + "|" + a["design"] for a in candidates] == d["ids"].tolist()
    if group != "original":
        assert not set(d["ids"]) & {a["study"] + "|" + a["design"] for a in old}
    inputs = batch([encode(*get_maps(d, i)) for i in range(len(candidates))])
    grp = np.array([a["study"] for a in candidates])
    out = {}
    for k in keys:
        g = [a for a in candidates if a["study"] == k]
        assert len(g) == (24 if group == "freshD" else 34)
        out[k + "_ids"] = np.array([a["design"] for a in g])
        out[k + "_room"] = np.array([float(a["min_area_B"]) for a in g])
        out[k + "_cap"] = float(next(a["cap"] for a in old if a["study"] == k))
        out[k + "_proxy"] = inputs[3][grp == k].numpy().astype(float)
        for mode in ["stage3", "centered"]:
            preds = []
            for seed in [27, 43, 71]:
                m = BaffleGraph()
                m.load_state_dict(
                    torch.load(
                        "s4/weights/%s_%s_%s.pt" % (mode, k, seed),
                        weights_only=True,
                        map_location="cpu",
                    )
                )
                with torch.no_grad():
                    y = m(*(a[grp == k] for a in inputs)).numpy()
                if group == "original":
                    np.testing.assert_allclose(
                        y,
                        np.load("s4/pred/%s_%s_%s.npy" % (mode, k, seed))[:34],
                        atol=1.0e-6,
                    )
                preds.append(y.astype(float))
                if mode == "stage3" and seed == 27:
                    out[k + "_score"] = (
                        (m.offset + m.slope * inputs[3][grp == k])
                        .numpy()[None]
                        .astype(float)
                    )
            out[k + "_" + mode] = np.stack(preds)
        out[k + "_blend"] = np.vstack([out[k + "_stage3"], out[k + "_centered"]])
        if group == "original":
            ans = [[float(a["A"]), float(a["B"])] for a in g]
        else:
            ans = []
            for a in g:
                base = "source/runs/%s-%s-%s-0-" % (k, a["rail"], a["source"])
                ab = []
                for s, m in [("4-A", "extended"), ("3-B", "core")]:
                    z = json.load(open(base + s + ".json"))
                    assert (
                        z["passed"]
                        and z["index"] == 0
                        and z["steps"] > 0
                        and z["mach"] < 0.15
                        and abs(z["flux_err"]) < 0.001
                        and z["discard"] < 0.01
                        and z[m] > 0
                    ), z
                    ab.append(z[m])
                ans.append(ab)
        out[k + "_y"] = np.array(ans)
    np.savez_compressed(group + ".npz", **out)


if __name__ == "__main__":
    make(sys.argv[1])
