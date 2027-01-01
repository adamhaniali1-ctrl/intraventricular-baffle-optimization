from benchmark import *


def choices():
    plans = {}
    for mode in (
        "frozen",
        "graph",
        "sum",
        "sum_local",
        "grid_local",
        "aux",
        "sum_shared",
    ):
        for rule in ["both", "matched", "ei", "five"]:
            plans[mode + "_" + rule] = spec(mode, rule)
        for rule in ["both", "ei"]:
            plans[mode + "_gp_" + rule] = spec(mode, rule, cal="gp")
        plans[mode + "_alarm"] = spec(mode, "both", alarm=True)
        plans[mode + "_best"] = spec(mode, "ei", first="best")
    return plans


if __name__ == "__main__":
    evaluate(dev, choices(), "policies")
