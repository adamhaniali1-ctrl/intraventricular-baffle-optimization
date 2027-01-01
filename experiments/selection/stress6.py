from fifth6 import *


def stress():
    d = dict(np.load("freshD.npz"))
    for k in keys:
        arr = []
        for ident in d[k + "_ids"]:
            vals = []
            for suf, field in [("4-A", "extended"), ("3-B", "core")]:
                z = json.load(
                    open(
                        "source/runs/"
                        + k
                        + "-"
                        + ident.replace("/", "-")
                        + "-1-"
                        + suf
                        + ".json"
                    )
                )
                assert (
                    z["passed"]
                    and z["index"] == 0
                    and z["steps"] > 0
                    and z["mach"] < 0.15
                    and abs(z["flux_err"]) < 0.001
                    and z["discard"] < 0.01
                    and z[field] > 0
                ), z
                vals.append(z[field])
            arr.append(vals)
        d[k + "_y"] = np.array(arr)
    np.savez_compressed("wallD.npz", **d)


if __name__ == "__main__":
    stress()
    for g in ["freshD", "wallD"]:
        experiments([g], [main] + lock["comparisons"], g)
        run5(g)
        sw.write(g + "_bands.csv", interval([g], json.load(open("cal6.json"))))
