"""Replay four selections for a benchmark chamber. Print simulated measurements only after selection."""

from evaluate import *
from model import BaffleGraph


def infer(k, mode):
    torch.set_num_threads(1)
    g, Z, Y = data()
    rows = [r for r in g if r["study"] == k]
    assert len(rows) == 34
    ids = [r["design"] for r in rows]
    room = np.array([float(r["min_area_B"]) for r in rows])
    held = np.array([a["study"] == k for a in g])
    inputs = [a[:102][held] for a in Z[:4]]
    raw = []
    for s in seeds:
        net = BaffleGraph()
        net.load_state_dict(
            torch.load(
                f"weights/{mode}_{k}_{s}.pt", map_location="cpu", weights_only=True
            )
        )
        with torch.no_grad():
            pred = net(*inputs).numpy()
        np.testing.assert_allclose(
            pred, np.load(f"pred/{mode}_{k}_{s}.npy")[:34], atol=1e-6
        )
        raw.append(pred)
    return rows, ids, room, np.mean(raw, axis=0).astype(float)


def replay(k, mode, mult):
    rows, ids, room, pred = infer(k, mode)
    cap = float(rows[0]["cap"]) * mult
    first = pick(None, cap, room, ids)[0]

    def simulate(idx):
        return np.array([float(rows[idx][x]) for x in "AB"])

    anchor = simulate(first)
    chosen = pick(pred, cap, room, ids, np.log(anchor))
    print("Archive replay", mode, "study", k, "B limit", round(cap, 5))
    for ix in chosen:
        h = anchor * np.exp(pred[ix] - pred[first])
        obs = anchor if ix == first else simulate(ix)
        print(
            ids[ix],
            "reference" if ix == first else "estimate " + str(h.round(4)),
            "simulation",
            obs.round(4),
            "qualifies",
            bool(obs[1] <= cap),
        )
    return chosen


if __name__ == "__main__":
    import argparse

    q = argparse.ArgumentParser()
    q.add_argument("--mode", choices=["stage3", "centered"], default="centered")
    q.add_argument("--study", choices=studies, default="025")
    q.add_argument("--multiplier", type=float, default=1.0)
    args = q.parse_args()
    replay(args.study, args.mode, args.multiplier)
