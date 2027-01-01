from benchmark import *

plans = {}
for mode in ("frozen", "graph", "simple", "simple75"):
    for cal in ("local", "gp"):
        for rule in ("ei", "gain1", "gain0.5", "fork", "always_ei"):
            plans[mode + "_" + cal + "_" + rule] = spec(mode, rule, cal=cal)
if __name__ == "__main__":
    evaluate(dev, plans, "options")
