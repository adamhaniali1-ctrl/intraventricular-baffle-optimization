"""Two complete MRI-derived contour hypotheses. Shared parameters and a rejection option."""

import torch, numpy as np
from torch import nn
from torch.nn import functional as F
from pathlib import Path
from functools import lru_cache
from proposals import vectorize

MODES = ("select", "uniform", "meta", "absolute")
LIMIT = float(np.exp(-1))


class Judge(nn.Module):
    def __init__(self, mode):
        super().__init__()
        assert mode in MODES
        self.mode = mode
        self.register_buffer("mu", torch.zeros(14))
        self.register_buffer("sd", torch.ones(14))
        self.sector = nn.Linear(6, 4)
        self.head = nn.Linear(12, 1)

    def forward(self, meta, arcs, weights):
        a = (meta - self.mu[:8]) / self.sd[:8]
        b = (arcs - self.mu[8:]) / self.sd[8:]
        y = torch.tanh(self.sector(b.clamp(-4, 4)))
        if self.mode != "uniform":
            y = y * weights[..., None]
        pooled = y.mean(-2)
        if self.mode == "meta":
            pooled = pooled * 0.0
        return self.head(torch.cat([a.clamp(-4, 4), pooled], -1)).squeeze(-1)


def tensors(rows):
    return tuple(
        torch.tensor(np.stack([r[k] for r in rows]), dtype=torch.float32)
        for k in ("meta", "arcs", "weights", "valid")
    )


@lru_cache(None)
def load_judge():
    state = torch.load(
        Path(__file__).with_name("selector.pt"), map_location="cpu", weights_only=True
    )
    from fetch_orig import TRAIN

    assert state["ids"] == TRAIN and state["mode"] == "select"
    m = Judge("select")
    m.load_state_dict(state["weights"])
    return m.eval()


@torch.no_grad()
def scores(net, rows):
    meta, arcs, weights, valid = tensors(rows)
    pred = net(meta, arcs, weights).sigmoid().numpy()
    return np.where(valid.numpy() > 0, pred, -1.0)


def choose(s, gate):
    if gate:
        return None, gate
    if max(s) < 0:
        return None, "no_trace"
    if max(s) < LIMIT:
        return None, "low_predicted_quality"
    return ("local" if s[1] >= s[0] else "anchor"), None


def predict(V, A):
    from proposals import generate
    from automatic import load_locator

    pair = generate(V, A, (load_locator("coarse"), load_locator("fine")))[0]
    s = scores(load_judge(), [vectorize(pair)])[0]
    which, reason = choose(s, pair["gate"])
    out = dict(
        status="review",
        research_only=True,
        requires_review=True,
        clinical_use=False,
        loop_ras_mm=None,
        choice=which,
        quality_scores={
            k: float(x) if x >= 0 else None for k, x in zip(("anchor", "local"), s)
        },
        quality_threshold=LIMIT,
        calibrated=False,
    )
    if which is None:
        return dict(out, reason=reason)
    from uncertainty import describe

    item = pair["items"][which]
    return dict(
        out,
        status="candidate",
        loop_ras_mm=item["loop"].tolist(),
        correction=item["action"],
        conditional_shape=describe(item["detail"]["inputs"], item["loop"]),
    )


if __name__ == "__main__":
    from scan import load_scan
    import argparse, json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mri", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    result = predict(*load_scan(args.mri))
    s = json.dumps(result, allow_nan=False, indent=2)
    with args.output.open("x") as f:
        f.write(s + "\n")
    print(result["status"], "Research only. All outputs require review.")
