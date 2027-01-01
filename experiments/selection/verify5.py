from sweep5 import *
from policy import estimate
import json


def check():
    matched = 0
    for group in ["original", "new", "freshB"]:
        results = read(group + "_results.csv")
        if group == "original":
            before = read("s4/stress.csv")
            for name in ["stage3", "centered", "score"]:
                a = next(r for r in before if r["mode"] == name)
                b = next(
                    r for r in results if r["mode"] == name and r["method"] == "static"
                )
                assert (
                    abs(float(a["exact"]) - float(b["exact"])) < 0.0001
                    and abs(float(a["conditional_excess"]) - float(b["avg"])) < 0.0001
                )
        for suffix in ["", "_dual"]:
            paths = read(group + suffix + "_paths.csv")
            for k in ("000", "025", "035"):
                for mode, method in (
                    [
                        ("stage3", "static"),
                        ("centered", "adaptive"),
                        ("centered", "static"),
                    ]
                    if not suffix
                    else [
                        ("net75", "greedy"),
                        ("net75", "static"),
                        ("net75", "adaptive"),
                    ]
                ):
                    c, y, b = load(group, k, mode)
                    branch = [
                        z
                        for z in paths
                        if z["mode"] == mode
                        and z["study"] == k
                        and z["method"] == method
                        and float(z["scale"]) == 1.0
                    ]
                    assert (
                        len(branch)
                        and abs(float(branch[0]["lo"]) - 0.95) < 1.0e-10
                        and abs(float(branch[-1]["hi"]) - 1.2) < 1.0e-10
                    )
                    for q, z in zip(branch, branch[1:]):
                        assert abs(float(q["hi"]) - float(z["lo"])) < 1.0e-10
                    for row in branch:
                        l, h = float(row["lo"]), float(row["hi"])
                        if h - l < 1.0e-11:
                            continue
                        for frac in [0.21, 0.79]:
                            v = (l + frac * (h - l)) * b
                            # Isolated lookup. Each query is charged and must be unique.
                            log = []

                            def observe(j):
                                assert j not in log and len(log) < 4
                                log.append(j)
                                return y[j].copy()

                            idx, seen, mu, best = run(c, v, observe, method)
                            assert log == idx and len(log) == 4
                            assert row["picks"] == " ".join(c.ids[j] for j in idx)
                            assert row["selected"] == (
                                c.ids[best] if best is not None else ""
                            )
                            qualified = [j for j in range(34) if y[j, 1] <= v]
                            assert row["opt"] == (
                                c.ids[min(qualified, key=lambda j: y[j, 0])]
                                if qualified
                                else ""
                            )
                            matched += 1
                    # Alter the entire unqueried response surface. Decisions must stay identical.
                    idx, _, _, _ = run(c, b, lambda j: y[j], method)
                    z = y.copy()
                    z[[i for i in range(34) if i not in idx]] *= 15
                    assert run(c, b, lambda j: z[j], method)[0] == idx
                    assert run(c, b * 0.01, lambda j: y[j], method)[3] is None
    files = [
        Path("source/runs")
        / (r["study"] + "-" + r["design"].replace("/", "-") + "-0-" + s + ".json")
        for group in ["new", "freshB"]
        for r in read("source/" + group + ".csv")
        for s in ["4-A", "3-B"]
    ]
    assert len(files) == 408
    for fn in files:
        z = json.load(open(fn))
        assert (
            z["tag"] == "fresh"
            and z["passed"]
            and z["flux_err"] < 0.001
            and z["mach"] < 0.15
            and z["steps"] > 0
            and z["discard"] < 0.01
        )
    for k in ("000", "025", "035"):
        assert (
            len(
                set(
                    sum(
                        [
                            load(group, k, "net75")[0].ids
                            for group in ("original", "new", "freshB")
                        ],
                        [],
                    )
                )
            )
            == 102
        )
    print(
        "Verified",
        matched,
        "branch points with four separate consecutive queries each and 408 new solver files.",
    )


if __name__ == "__main__":
    check()
