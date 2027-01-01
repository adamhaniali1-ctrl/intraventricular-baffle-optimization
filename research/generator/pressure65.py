from summary65 import *


def main():
    d = json.load(open("rerun65.json")) + json.load(open("resolution65.json"))
    if any(not a["passed"] or a["flux_err"] >= 0.001 for a in d):
        raise ValueError("incomplete numerical run")
    full = []
    for r in d:
        if r["side"] != "A" or r["D"] != 4:
            continue
        group = sorted(
            [
                a
                for a in d
                if all(a[s] == r[s] for s in ["side", "wall", "key", "index"])
            ],
            key=lambda a: a["D"],
        )
        assert [a["D"] for a in group] in [[4, 6], [4, 6, 8]]
        row = {s: r[s] for s in ["key", "wall", "index"]}
        for h in ["pressure", "extended", "core"]:
            vals = [a[h] for a in group]
            if not np.isfinite(vals).all() or min(vals) <= 0:
                raise ValueError("invalid readings")
            row[h + "_4"] = vals[0]
            row[h + "_6"] = vals[1]
            row[h + "_8"] = vals[2] if len(vals) == 3 else None
            row[h + "_46"] = abs(vals[1] / vals[0] - 1) * 100
            row[h + "_68"] = (
                abs(vals[2] / vals[1] - 1) * 100 if len(vals) == 3 else None
            )
        full.append(row)
    csvwrite("probes65.csv", full)
    for h in ["pressure", "extended", "core"]:
        for s in ["46", "68"]:
            v = [a[h + "_" + s] for a in full if a[h + "_" + s] != None]
            print(h, s, len(v), np.median(v), max(v))
    out = []
    for k in studies:
        g = [a for a in full if a["key"] == k]
        if not g:
            continue
        out.append(
            dict(
                key=k,
                inside4=max(a["extended_4"] for a in g),
                inside6=max(a["extended_6"] for a in g),
                max46=max(a["extended_46"] for a in g),
                max68=max(a["extended_68"] for a in g if a["extended_68"] != None),
                port68=max(a["pressure_68"] for a in g if a["pressure_68"] != None),
                decision="withhold ranking",
            )
        )
    csvwrite("numerics65.csv", out)


if __name__ == "__main__":
    main()
