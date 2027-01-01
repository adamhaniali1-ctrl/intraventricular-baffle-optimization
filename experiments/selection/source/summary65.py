from validate65 import *


def rows(name):
    return list(csv.DictReader(open(name + ".csv")))


def classify(rim, geometry, flow, cap):
    if not rim:
        return "review_inlet"
    if not geometry:
        return "review_pattern"
    fixtures = {
        (s, D, b, ix)
        for s, ds, ixs in [("A", [4, 6], range(23)), ("B", [3, 4], [0])]
        for D in ds
        for b in (0, 1)
        for ix in ixs
    }
    if (
        len(flow) != 96
        or {(a["side"], a["D"], a["wall"], a["index"]) for a in flow} != fixtures
    ):
        return "incomplete"
    if not all(
        a["passed"] and np.isfinite(a["value"]) and a["value"] > 0 for a in flow
    ):
        return "review_numerical"
    if max(a["value"] for a in flow if a["side"] == "B") > cap:
        return "above_cap"
    return "benchmark_pass"


def material(k):
    g = np.load("fits/" + k + "-8.npz")
    f, r, x, y, U, b = [g[n] for n in ("f", "r", "shape0", "shape1", "maps", "betas")]
    records = []
    for beta in sorted(set([*b, 0.05, 0.175, 0.375, 0.625, 0.875])):
        w = min(np.searchsorted(b, beta, side="right"), len(b) - 1)
        t = (beta - b[w - 1]) / (b[w] - b[w - 1])
        uv = U[w - 1] + t * (U[w] - U[w - 1])
        X = x + beta * (y - x)
        # Singular values from pattern to deployed surface.
        s = 1 / levels(X, uv, f)[1][:, ::-1]
        i, j, l = uv[f].transpose(1, 0, 2)
        A = j - i
        B = l - i
        area = 0.5 * (A[:, 0] * B[:, 1] - A[:, 1] * B[:, 0])
        assert area.min() > 0
        e = np.abs(s - 1).max(axis=1)
        records.append(
            dict(
                key=k,
                wall=beta,
                sheet_area=area.sum(),
                extension=s.max() - 1,
                shortening=1 - s.min(),
                over5=area[e > 0.05].sum() / area.sum(),
                over10=area[e > 0.10].sum() / area.sum(),
                over15=area[e > 0.15].sum() / area.sum(),
            )
        )
    assert np.ptp([r["sheet_area"] for r in records]) < 1e-7
    return records


def summarize():
    result = []
    allstrain = []
    fluid = json.load(open("rerun65.json"))
    for k in studies:
        s = [r for r in rows("geometry65") if r["key"] == k]
        pool = [r for r in rows("accepted65") if r["key"] == k]
        oldk = [r for r in rows("ranked") if r["key"] == k]
        cap = float(oldk[0]["cap"])
        assert len(s) == 22
        geo = all(a["geometry_pass"] == "True" for a in s)
        rim = bool(
            bound(k) > 0
            and all(a["orientations"] == "8" and float(a["min_rim"]) > 0 for a in s)
        )
        ff = [r for r in fluid if r["key"] == k]
        code = classify(rim, geo, ff, cap)

        def pressure(side, D):
            return max(
                (r["value"] for r in ff if r["side"] == side and r["D"] == D),
                default=None,
            )

        mat = material(k)
        allstrain += mat
        result.append(
            dict(
                key=k,
                status=code,
                old=len(oldk),
                unique=len(pool),
                pattern_pass=sum(a["pattern"] == "True" for a in pool),
                shortlist=sum(a["screen"] == "True" for a in pool),
                box_margin=bound(k),
                peak_K=max(float(a["K"]) for a in s),
                peak_scale=max(float(a["scale"]) for a in s),
                peak_edge=max(float(a["edge"]) for a in s),
                peak_extension=max(a["extension"] for a in mat),
                peak_shortening=max(a["shortening"] for a in mat),
                A4=pressure("A", 4),
                A6=pressure("A", 6),
                B3=pressure("B", 3),
                B4=pressure("B", 4),
                cap=cap,
                solves=len(ff),
            )
        )
    csvwrite("material65.csv", allstrain)
    csvwrite("decisions65.csv", result)


if __name__ == "__main__":
    summarize()
