from sweep5 import *
from policy import estimate
import json

out = {}
for group in ["original", "new", "freshB"]:
    for k in ["000", "025", "035"]:
        c, y, b = load(group, k, "net75")
        cases = []
        for j in range(95, 121):
            cap = j / 100 * b
            trials = []
            for m in ["greedy", "static"]:
                idx, seen, guesses, win = run(c, cap, lambda i: y[i], m)
                best, _, e = assess(y, idx, cap)
                frames = [np.exp(c.mean).round(7).tolist()]
                for n in range(1, 5):
                    frames.append(
                        np.exp(estimate(c, idx[:n], seen[:n], m == "greedy")[0])
                        .round(7)
                        .tolist()
                    )
                trials.append(
                    dict(idx=idx, frames=frames, win=win, extra=e, best=int(best))
                )
            cases.append(trials)
        out[group + k] = dict(ids=c.ids, results=y.tolist(), base=b, cases=cases)
Path("Baffle-Selection-Replay.html").write_text(
    Path("template.html")
    .read_text()
    .replace("/*PAYLOAD*/", json.dumps(out, separators=(",", ":"), allow_nan=False))
)
