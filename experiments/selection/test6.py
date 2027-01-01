from uncertainty6 import *

if __name__ == "__main__":
    plans = [main] + lock["comparisons"]
    qs = json.load(open("cal6.json"))
    experiments(["freshC"], plans, "holdout6")
    sw.write("holdout6_bands.csv", interval(["freshC"], qs))
    sw.write("holdout6_flags.csv", review(["freshC"], qs))
