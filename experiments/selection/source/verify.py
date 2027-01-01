from compare import *


def verify():
    assert valid_keys == ["000", "025", "035"] and min(preflight("034")) < 0
    records = [json.load(open(p)) for p in Path("runs").glob("*.json")]
    assert len(records) == 456
    assert all(
        a["passed"]
        and a["steps"] > 0
        and a["mach"] < 0.15
        and abs(a["flux_err"]) < 0.001
        and a["discard"] < 0.01
        for a in records
    )
    for s in rows("summary"):
        k = s["key"]
        candidates = rows(k + "-pool")
        tested = rows(k + "-screen")
        assert len(candidates) == int(s["pool"]) and len(tested) == int(s["screened"])
        assert len({a["idx"] for a in tested}) == len(tested)
        ok = {
            r["idx"]
            for r in tested
            if r["pattern"] == "True" and int(r["tested"]) == 11
        }
        assert len(ok) == int(s["observed_pass"])
        for tag in ("-distinct", "-extra"):
            shapes = rows(k + tag)
            assert len(shapes) == (20 if tag == "-extra" else int(s["confirmed10"]))
            assert all(a["idx"] in ok for a in shapes)
            z = np.stack(
                [
                    descriptors(k, int(a["rail"]), a["source"], float(a["amplitude"]))[
                        1
                    ]
                    for a in shapes
                ]
            )
            assert (distances(z) + np.eye(len(z))).min() >= 0.10
        g = [r for r in rows("designs") if r["key"] == k]
        assert len(set(a["id"] for a in g)) == len(g) == 34 and all(
            a["complete"] == "True" for a in g
        )
        v = np.array([[float(r["A4w0"]), float(r["B3w0"])] for r in g])
        assert np.array_equal(pareto(v), [a["front"] == "True" for a in g])
        assert all(
            (float(a["B3w0"]) <= float(a["cap"])) == (a["under"] == "True") for a in g
        )
        for a in rows("baseline") + rows("reserve"):
            if a["key"] != k:
                continue
            sel = [i for i, q in enumerate(g) if q["id"] in a["picks"].split()]
            assert len(sel) == int(a.get("budget", 4))
            assert np.isclose(
                hv(scaled(v)[sel]) / hv(scaled(v)),
                float(a.get("geometry", a.get("coverage"))),
            )
        print(k, len(ok), "passes", pareto(v).sum(), "trade-offs")
    print("Checks passed.")


if __name__ == "__main__":
    verify()
