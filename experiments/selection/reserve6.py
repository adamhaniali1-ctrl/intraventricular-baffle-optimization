from experiment6 import *

if __name__ == "__main__":
    plans = [
        (m, f"reserve{gain}", s)
        for m in modes
        for gain in [10, 15, 20, 30]
        for s in [0.75, 1.0]
    ]
    experiments(dev, plans, "reserve6")
