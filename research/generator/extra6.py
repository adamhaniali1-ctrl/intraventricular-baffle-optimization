from solve6 import *
from sim import case

if __name__ == "__main__":
    extra = [
        (r["key"], r["id"])
        for r in csv.DictReader(open("screen.csv"))
        if r["extra"] == "True"
    ]
    if extra:
        run([(k, j, 4, list(range(23))) for k, j in extra])
    for k, j in extra:
        a = case(k, j, 3, "B", limit=22000)
        a["passed"] = bool(
            a["steps"] > 0
            and a["flux_err"] < 0.001
            and a["mach"] < 0.15
            and a["discard"] < 0.01
        )
        (Path("fluid") / f"{k}-{j}-B.json").write_text(json.dumps(a, default=float))
