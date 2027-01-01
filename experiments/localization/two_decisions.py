"""Post hoc control using separate pairwise and quality logits with no shared fitted coefficients."""

import numpy as np, csv, sys, json
from pathlib import Path
from scipy.optimize import minimize
from scipy.special import expit
from fetch_orig import TRAIN, TEST
from build_selection import load, folds
from fit_judge import dataset
from proposals import generate, vectorize
from automatic import load_locator
from scan import load_scan


def features(row):
    a = row["arcs"]
    w = row["weights"]
    b = (a * w[..., None]).mean(1)
    return np.concatenate((row["meta"], b), axis=1).astype("d")


def logit(X, Y, W):
    X = np.array(X)
    y = np.array(Y)
    w = np.array(W)
    if not len(X) or len(set(Y)) != 2:
        return None
    for t in [0, 1]:
        j = y == t
        w[j] *= 0.5 / w[j].sum()
    assert np.isfinite(X).all() and np.isfinite(w).all()
    mu = np.einsum("i,ij->j", w, X)
    sd = np.maximum(0.05, np.sqrt(np.einsum("i,ij->j", w, (X - mu) ** 2)))
    z = np.column_stack([np.clip((X - mu) / sd, -4, 4), np.ones(len(y))])

    def objective(b):
        u = np.einsum("ij,j->i", z, b)
        cost = w @ (np.logaddexp(0, u) - y * u) + 0.025 * b[:-1] @ b[:-1]
        grad = np.einsum("ij,i->j", z, w * (expit(u) - y)) + 0.05 * np.r_[b[:-1], 0.0]
        return cost, grad

    r = minimize(objective, np.zeros(z.shape[1]), jac=True, method="L-BFGS-B")
    assert r.success
    return dict(mu=mu.tolist(), sd=sd.tolist(), coeff=r.x.tolist())


def fit(data, ids):
    assert set(ids) <= set(TRAIN)
    x, y, w = [], [], []
    a, b, c = [], [], []
    for i in ids:
        good = [r for r in data[i] if r["valid"].any()]
        pairs = [r for r in good if r["valid"].all() and np.isfinite(r["radius"])]
        for r in good:
            f = features(r)
            for j in np.flatnonzero(r["valid"]):
                x.append(f[j])
                y.append(int(r["errors"][j] <= r["radius"]))
                w.append(1.0 / len(good) / r["valid"].sum())
        for r in pairs:
            f = features(r)
            a.append(f[1] - f[0])
            b.append(int(r["errors"][1] < r["errors"][0]))
            c.append(1.0 / len(pairs))
    return dict(quality=logit(x, y, w), preference=logit(a, b, c))


def get(m, x, default):
    if m is None:
        return default
    z = np.clip((x - np.array(m["mu"])) / np.array(m["sd"]), -4, 4)
    return float(expit(np.r_[z, 1.0] @ m["coeff"]))


def decide(m, r):
    f = features(r)
    v = r["valid"]
    s = [get(m["quality"], f[j], 0.0) if v[j] else -1.0 for j in (0, 1)]
    pref = get(m["preference"], f[1] - f[0], 1.0) if v.all() else None
    j = int(pref >= 0.5) if pref is not None else int(v[1])
    forced = ("anchor", "local")[j] if v.any() else ""
    choice = ""
    if max(s) >= 0.5 and not str(r["gate"]):
        choice = ("anchor", "local")[j if s[j] >= 0.5 else 1 - j]
    return s, pref, forced, choice


def experiment(root):
    data = dataset(root)
    full = fit(data, TRAIN)
    Path("separate.json").write_text(json.dumps(full, indent=2, allow_nan=False))
    records = []
    for i in TRAIN + TEST:
        if i in TRAIN:
            ids = [j for j in TRAIN if folds[i] == folds[j] and i != j]
            assert len(ids) == 15
            m = fit(data, ids)
            r = data[i][0]
        else:
            m = full
            r = load(root, i)[0]
        s, pref, forced, choice = decide(m, r)
        records.append([i, *s, pref, forced, choice or "review"])
    with open("separate.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow("id anchor_score local_score prefer_local forced selected".split())
        out.writerows(records)


def infer(path):
    m = json.loads(Path(__file__).with_name("separate.json").read_text())
    pair = generate(*load_scan(path), (load_locator("coarse"), load_locator("fine")))[0]
    s, pref, forced, choice = decide(m, dict(vectorize(pair), gate=pair["gate"]))
    return dict(
        research_only=True,
        requires_review=True,
        clinical_use=False,
        calibrated=False,
        status="candidate" if choice else "review",
        choice=choice or None,
        loop_ras_mm=pair["items"][choice]["loop"].tolist() if choice else None,
        gate=pair["gate"] or None,
        prefer_local=pref,
        quality_scores=[q if q >= 0 else None for q in s],
    )


if __name__ == "__main__":
    if len(sys.argv) == 2:
        experiment(Path(sys.argv[1]))
    else:
        result = infer(Path(sys.argv[1]))
        with Path(sys.argv[2]).open("x") as f:
            json.dump(result, f, indent=2, allow_nan=False)
        print(result["status"], "Experimental only. Review required.")
