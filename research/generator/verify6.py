from rim6 import *
from collections import Counter
from copy import deepcopy
from results6 import layout_audit


def rows(fn):
    return list(csv.DictReader(open(fn + ".csv")))


def verify():
    assert __debug__
    key = "034"
    p = json.load(open("Prediction/034.json"))
    s = json.load(open("Scenarios/034.json"))
    for case in range(5):
        src = deepcopy(s)
        if case == 0:
            src["digest"] = "0" * 64
        if case == 1:
            src["samples"].pop()
        if case == 2:
            src["samples"][0]["points"][0][1] = float("nan")
        if case == 3:
            src["samples"][1]["name"] = src["samples"][2]["name"]
        if case == 4:
            src["samples"][10]["points"] = [[1, 1, 1]] * 64
        try:
            parse(p, src, key)
        except ValueError:
            continue
        raise AssertionError(case)
    # Move one outline in 3D. The mapping must preserve that shift and leave all others unchanged.
    src = deepcopy(s)
    src["samples"][0]["points"] = np.array(src["samples"][0]["points"]) + [
        1.0,
        -2.0,
        0.0,
    ]
    r, meta = parse(p, src, key)
    a, _ = data(key)
    assert np.allclose(
        np.linalg.norm(r[1] - a[1], axis=1) * meta[0]["scale_mm_per_fixture_unit"],
        np.sqrt(5),
    )
    assert np.array_equal(r[2:], a[2:])
    # Two apparently safe endpoints can straddle a kink in a rail.
    plan = np.tile([3.0, 11.0, 2.0], (15, 1))
    plan[7, 0] = 6.0
    assert (
        margins(
            plan, np.array([[6.0, 4.0, 0], [8.0, 4.0, 0], [8.0, 8.0, 0], [6.0, 8.0, 0]])
        )[0]
        < 0
    )
    assert len(rows("screen")) == 784 and len(rows("outlines")) == 92
    assert len(rows("rotations")) == 57 * 8
    assert len(rows("pairs")) == 1311
    assert Counter(a["status"] for a in rows("pairs")) == {
        "ok": 1272,
        "depth": 26,
        "boundary": 13,
    }
    assert len(rows("ranked")) == 57 and len(rows("fine")) == 4
    for k in studies:
        q = mapped(k)
        assert (
            abs(np.cross(q[0], np.roll(q[0], -1, axis=0))[:, 2].sum() / 2 - 9) < 1e-6
            or abs(np.cross(q[0], np.roll(q[0], -1, axis=0))[:, 2].sum() / 2 + 9) < 1e-6
        )
        for row in rows("ranked"):
            if row["key"] != k:
                continue
            j = row["id"]
            a = plans(k)[j]
            frozen = a.copy()
            for D in (4, 6):
                path = Path("fluid") / f"{k}-{j}-{D}.json"
                if D == 6 and not path.exists():
                    continue
                d = json.load(open(path))
                assert len(d) == 23
                for i, t in enumerate(d):
                    assert (t["key"], t["id"], t["D"], t["index"]) == (k, j, D, i)
                    scores = margins(a, q[i])
                    assert np.allclose(scores, [t["margin"], t["buffer"]])
                    if min(scores) <= 0:
                        assert not t["passed"] and "pressure" not in t
                    else:
                        assert (
                            t["passed"]
                            and t["flux_err"] < 0.001
                            and t["steps"] > 0
                            and t["mach"] < 0.15
                            and t["lost"] == 0
                            and t["pressure"] > 0
                        )
                if D == 4:
                    if row["worst"]:
                        assert np.isclose(
                            max(x["pressure"] for x in d), float(row["worst"])
                        )
                    else:
                        assert not all(x["passed"] for x in d)
            assert np.array_equal(a, frozen)
            assert not layout_audit(k, j)["template_ok"]
    assert not any(a["combined"] for a in rows("summary"))
    assert sum(a["pass_25"] == "True" for a in rows("ranked")) == 28
    assert sum(a["pass_50"] == "True" for a in rows("ranked")) == 0
    print(
        "Passed malformed input tests, 3D translation, seam crossing, 57 pattern checks and 1,403 primary and fine-grid records."
    )


if __name__ == "__main__":
    verify()
