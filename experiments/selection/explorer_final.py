from final_data import *
from benchmark import predict, restrict, search

config = json.loads(Path("frozen.json").read_text())
m, n, p, cal, al, first = config["settings"]


def build():
    out = {}
    for k in rep + test[:4]:
        stress = k not in rep
        slots = list(range(1, 24, 2)) if stress else list(range(24))
        c = restrict(predict(k, m, n)[0], slots)
        Y = outcomes(k, slots)
        d = dict(
            ids=c.ids,
            Y=Y.tolist(),
            profiles=np.round(local(k, slots), 6).tolist(),
            base=float(Y[c.anchor, 1]),
            runs=[],
        )
        if stress:
            d.update({q: outcomes(k, slots, q).tolist() for q in ("redraw", "fine")})
        for pct in range(100, 161):
            cap = Y[c.anchor, 1] * (pct / 100)
            t = search(c, cap, lambda j: Y[j], p, cal, al, first)
            winner = int(t.selected)
            best = int(min(np.flatnonzero(Y[:, 1] <= cap), key=lambda i: Y[i, 0]))
            d["runs"].append([list(map(int, t.picks)), winner, best])
        out[f"{k:03}"] = d
    return out


if __name__ == "__main__":
    data = build()
    examples = []
    for k, d in data.items():
        for j, (p, w, b) in enumerate(d["runs"]):
            cap = d["base"] * ((100 + j) / 100)
            examples.append(
                (
                    k,
                    100 + j,
                    len(p) == 5 and p[-1] == w,
                    100 * (d["Y"][w][0] / d["Y"][b][0] - 1),
                    "fine" in d and d["redraw"][w][1] > cap,
                )
            )
    selected = [
        next((a for a in examples if a[2]), examples[0]),
        max((a for a in examples if "fine" not in data[a[0]]), key=lambda z: z[3]),
        next(a for a in examples if a[4] and a[3] < 1.0e-7),
    ]
    print(selected)
    page = (
        Path("demo_template.html")
        .read_text()
        .replace("DATA_HERE", json.dumps(data, separators=(",", ":")))
        .replace("EXAMPLES_HERE", json.dumps([list(z[:2]) for z in selected]))
    )
    Path("Baffle-Selector-Replay.html").write_text(page)
