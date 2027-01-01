from selector_final import *
from final_data import (
    read,
    rep,
    trainids,
    dev,
    test,
    maps,
    local,
    outcomes,
    target,
    write,
)
from benchmark import predict, restrict
from geometry import x, y, inside
from collections import Counter
import hashlib


def assert_sources():
    tables = [read("source/designs" + s + ".csv") for s in ["7", "8", "_final", "_rep"]]
    tr = {(r["base"], r["template"]) for r in tables[0] if int(r["slot"]) % 2 == 0}
    assert len(tr) == 120
    for ix in [2, 3]:
        p = {(r["base"], r["template"]) for r in tables[ix]}
        assert len(p) == len(tables[ix]) and p.isdisjoint(tr)
    assert len(set(trainids + dev + test + rep)) == 42
    digests = set()
    for table in tables:
        for r in table:
            assert r["sha256"] not in digests
            digests.add(r["sha256"])
    total = Counter()
    for fn in sorted(Path("source/outputs_final").glob("*/*.json")):
        z = json.loads(fn.read_text())
        assert (
            z["passed"]
            and z["mach"] < 0.15
            and z["steps"] > 0
            and z["discard"] < 0.01
            and abs(z["flux_err"]) < 0.001
        )
        assert (
            min(z["profile"]) >= 0
            and abs(sum(z["profile"]) - 1) < 1.0e-7
            and z["value"] > 0
        )
        total[z["mode"]] += 1
    assert total == dict(local=340, test=480, fast=96, redraw=96, fine=96, rep=576)
    print(
        len(digests),
        "distinct gaps across four sets, 42 distinct walls. New route solves",
        sum(total.values()),
        total,
    )


def audit():
    records = read("rep_paths.csv")
    steps = 0
    stress = 0
    files = []
    for k in rep:
        c = predict(k, MODEL, LEVEL)[0]
        d = maps(k)
        Y = outcomes(k)
        profiles = local(k, range(24))
        H = lambda u: u[-(112**2) :].reshape(112, 112)
        v = prepare(
            c.ids,
            H(d["wall"][:, 2]),
            [H(z) for z in d["gap"]],
            inside(x, y, d["inlet"][:, :2]),
        )
        np.testing.assert_allclose(v.logpred, c.logpred, atol=1e-6)
        for row in records:
            if row["plan"] != CONFIG["name"] or int(row["k"]) != k:
                continue
            log = []
            cap = float(row["cap"])

            def simulate(key):
                assert key not in log
                log.append(key)
                i = c.ids.index(key)
                return Record(*Y[i], profiles[i])

            result = run(v, cap, simulate)
            assert result["nominal"] == row["chosen"] and log == row["tested"].split()
            assert 4 <= len(log) <= 5
            best = min(
                (i for i in range(len(Y)) if Y[i, 1] <= cap), key=lambda i: Y[i, 0]
            )
            assert row["best"] == c.ids[best]
            held = Y.copy()
            held[[i for i in range(24) if c.ids[i] not in log]] = [0.001, 1e5]
            replay = run(v, cap, lambda key: Record(*held[c.ids.index(key)]))
            assert (
                replay["nominal"] == result["nominal"]
                and list(replay["measured"]) == log
            )
            assert (
                result["nominal"] == result["shortlist"][0]
                and result["status"] == "nominal only"
            )
            files.append(
                dict(
                    k=k,
                    cap=cap,
                    shortlist=" ".join(result["shortlist"]),
                    count=len(result["shortlist"]),
                )
            )
            steps += 1
        assert (
            run(v, 0.0001, lambda key: Record(*Y[c.ids.index(key)]))["nominal"] is None
        )
        assert run(
            v,
            1.0,
            lambda key: Record(1.0, 0.5),
            max_nominal=4,
            repeat={"changed": lambda key: Record(2.0, 1.1)},
        )["failed_checks"] == ["changed"]
        assert (
            run(v, 1.0, lambda key: Record(1.0, 0.5), max_nominal=4)["nominal_pairs"]
            == 4
        )
    write("measured_shortlists.csv", files)
    print(
        "Verified",
        steps,
        "blind replays including modified untested measurements, 12 abstentions, 12 repeat failures, 12 fixed budgets.",
    )
    assert steps == 12 * 61
    for k in test[:4]:
        jj = list(range(1, 24, 2))
        c = restrict(predict(k, MODEL, LEVEL)[0], jj)

        def source(mode):
            val = outcomes(k, jj, mode)
            return lambda key: Record(*val[c.ids.index(key)])

        base = outcomes(k, jj)[c.anchor, 1]
        for pct in range(100, 161):
            a = run(
                c,
                base * (pct / 100),
                source("test"),
                repeat={"redraw": source("redraw"), "fine": source("fine")},
            )
            assert (
                a["repeat_pairs"] == 2
                and a["route_solves"] == 2 * a["nominal_pairs"] + 4
            )
            stress += 1
    print("Verified paired test accounting on", stress, "two-repeat stress settings.")


if __name__ == "__main__":
    from pathlib import Path

    assert_sources()
    audit()
