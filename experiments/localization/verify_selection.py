"""Recompute result invariants and verify the original production gate was preserved."""

import csv, numpy as np
from pathlib import Path
from judge import MODES, choose, load_judge, LIMIT, scores
from fetch_orig import TEST, TRAIN


def read(p):
    with open(p) as f:
        return list(csv.DictReader(f))


def run():
    choices = read("choices.csv")
    assert len(choices) == 60 and len({c["id"] for c in choices}) == 60
    old = {int(r["id"]): r for r in read("handoff.csv") if float(r["step"]) == 1.0}
    raw = {
        (int(z["id"]), z["method"]): [float(z["anchor_score"]), float(z["local_score"])]
        for z in read("judge_scores.csv")
    }
    assert len(raw) == 240
    for c in choices:
        i = int(c["id"])
        if c["original_gate"]:
            assert c["selected"] == "review"
        s = raw[i, "select"]
        pred = choose(s, c["original_gate"])[0] or "review"
        assert c["selected"] == pred
        if i in old:
            assert int(c["examples"]) == 1
            assert (not c["original_gate"] and c["local_traced"] == "1") == (
                old[i]["status"] == "candidate"
            )
            if old[i]["rim_mm"]:
                assert abs(float(old[i]["rim_mm"]) - float(c["local_mm"])) < 1e-5
        else:
            assert i in TRAIN and int(c["examples"]) == 7
    for r in read("returns.csv"):
        if r["rule"] != "select":
            continue
        group = [c for c in choices if c["group"] == r["group"]]
        out = [c for c in group if c["selected"] != "review"]
        assert len(out) == int(r["returns"])
        if r["mean_error_mm"]:
            assert np.isclose(
                np.mean([float(c[c["selected"] + "_mm"]) for c in out]),
                float(r["mean_error_mm"]),
            )
    for r in read("forced.csv"):
        if r["rule"] != "half":
            assert float(r["excess_mm"]) >= -1.0e-6
    assert sum(p.numel() for p in load_judge().parameters()) == 41
    print(
        "Verified 60 subjects, 240 scores, original baseline reproduction and gated outputs"
    )


if __name__ == "__main__":
    run()
