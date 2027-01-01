from pathlib import Path
import json
import compare7 as first, compare7b as second


def data():
    out = {}
    for lib in (first, second):
        for k in lib.cases:
            c, y, b = lib.get(k, "centered")
            node = {"base": b, "ids": c.ids, "y": y.tolist(), "paths": {}}
            for method in (
                "full",
                "both",
                "matched",
                "challenge",
                "geometry_tuned",
                "scalar",
                "five",
                "compact",
            ):
                if method not in lib.plans:
                    continue
                a, z, t = lib.get(k, lib.plans[method][0])
                assert a.ids == c.ids and t == b
                node["paths"][method] = []
                for step in range(100, 161):
                    cap = b * (step / 100.0)
                    p, w = lib.choose(a, cap, lambda j: y[j], method)
                    o, got, e = lib.sw.assess(y, p, cap)
                    assert w == got
                    node["paths"][method].append([[int(i) for i in p], int(w), int(o)])
            out[k] = node
    return out


if __name__ == "__main__":
    page = (
        Path("trace7.html")
        .read_text()
        .replace("DATA_JSON", json.dumps(data(), separators=(",", ":")))
    )
    Path("Baffle-ML-Stage-7-Replay.html").write_text(page)
