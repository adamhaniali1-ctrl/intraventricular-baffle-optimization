from resolution65 import *


def verify():
    assert __debug__
    assert len(rows("origins65")) == 57
    c = rows("accepted65")
    assert len(c) == 54 and sum(r["screen"] == "True" for r in c) == 42
    assert all(a["pattern"] == "True" for a in c)
    assert (
        len(rows("retries65")) == 3
        and sum(r["pattern"] == "False" for r in rows("cohort65")) == 1
    )
    assert set(np.where(preflight("034") <= 0)[0]) == {20, 21}
    assert (
        order([1, 3], [2, 2.5]) == "unresolved" and order([1, 1.5], [2, 2.5]) == "first"
    )
    assert json.load(open("order65.json"))["decision"] == "unresolved"
    run = json.load(open("rerun65.json"))
    checks = json.load(open("resolution65.json"))
    assert (
        len(run) == 288
        and len(checks) == 12
        and all(
            a["passed"]
            and a["steps"] > 0
            and a["mach"] < 0.15
            and a["flux_err"] < 0.001
            and a["discard"] < 0.01
            for a in run + checks
        )
    )
    for k in studies:
        g = [a for a in run if a["key"] == k]
        result = next(a for a in rows("decisions65") if a["key"] == k)
        cap = float(result["cap"])
        rim = bound(k) > 0
        assert classify(rim, True, g, cap) == result["status"]
        if rim:
            assert classify(True, True, g[:-1], cap) == "incomplete"
            assert classify(True, True, g + [g[-1]], cap) == "incomplete"
            assert classify(True, True, g, 0) == "above_cap"
            assert (
                classify(True, True, [dict(g[0], passed=False)] + g[1:], cap)
                == "review_numerical"
            )
        else:
            assert not g
        for D in (4, 8):
            data0 = np.load(f"fits/{k}-{D}.npz")
            f, r, x, y, U, b, d, z = [
                data0[n]
                for n in ("f", "r", "shape0", "shape1", "maps", "betas", "delta", "z")
            ]
            assert np.all(U[:, r] == U[0, r])
            assert np.allclose(y[r, 2] - x[r, 2], d[r])
            assert (data0["angles"] > 0).all() == rim
            records = [
                a for a in rows("geometry65") if a["key"] == k and int(a["D"]) == D
            ]
            assert len(records) == 11
            for a in records:
                beta = float(a["wall"])
                p = min(np.searchsorted(b, beta, side="right"), len(b) - 1)
                t = (beta - b[p - 1]) / (b[p] - b[p - 1])
                uv = U[p - 1] + t * (U[p] - U[p - 1])
                X = x + beta * (y - x)
                measured = metrics(X, uv, f, r)
                assert check(measured) and np.allclose(
                    measured,
                    [float(a[q]) for q in ("K", "scale", "edge", "flips_or_cross")],
                )
                assert (
                    float(a["areaA"]) >= 9
                    and float(a["areaB"]) >= 42
                    and a["connected"] != "False"
                )
                assert np.all(X[z > 0, 2] > (x[:, 2] - z + beta * d)[z > 0])
            assert not check(metrics(y, U[-1] * 1.7, f, r))
            assert not check(metrics(y, U[-1] * [1, -1], f, r))
    print(
        "Verified all eight fitted meshes, 88 wall scenarios, 300 flow records, missing runs, distortion faults, inlet rejection and ranking reversal."
    )


if __name__ == "__main__":
    verify()
