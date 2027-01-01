from experiment6 import *

if __name__ == "__main__":
    plans = [
        (m, f"soft{step}{u}", s)
        for m in modes
        for step in [3, 4]
        for u in ["", "u"]
        for s in [3.0, 6.0, 12.0]
    ]
    experiments(dev, plans, "soft6")
