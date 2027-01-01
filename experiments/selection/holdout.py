from benchmark import *


def plans_final():
    plans = {
        "original": spec("frozen", "both"),
        "proposal": spec("frozen", "gain1", cal="gp"),
        "old4": spec("frozen"),
        "old5": spec("frozen", "five"),
        "new4": spec("frozen", "ei", cal="gp"),
        "new5": spec("frozen", "always_ei", cal="gp"),
        "noGP4": spec("frozen", "ei"),
        "noGP": spec("frozen", "gain1"),
        "alarm": spec("frozen", "gain1", cal="gp", alarm=True),
        "bestFirst": spec("frozen", "gain1", cal="gp", first="best"),
        "cheap": spec("frozenSimple", "gain1", cal="gp"),
        "cheap4": spec("frozenSimple", "ei", cal="gp"),
        "cheap5": spec("frozenSimple", "always_ei", cal="gp"),
        "linear": spec("simple75", "gain1", cal="gp"),
        "tuned": spec("simple75", "tuned"),
        "grid": spec("grid", "gain1", cal="gp"),
    }
    for m in modes:
        for n in (5, 10):
            plans[f"{m}{n}"] = spec(m, "ei", n=n, cal="gp")
        plans[m + "_full"] = spec(m, "gain1", cal="gp")
    return plans


def decide(per):
    own = [r for r in per if r["limit"] == 160 and r["plan"] == "proposal"]
    diffs = []
    for lim in (160, 125):
        for main, other in [
            ("proposal", x) for x in plans_final() if x != "proposal"
        ] + [
            ("new4", "cheap4"),
            ("new5", "cheap5"),
            ("sum_local10", "graph10"),
            ("sum_local5", "graph5"),
            ("sum_local10", "sum10"),
            ("aux10", "graph10"),
        ]:

            def rows(label):
                return np.array(
                    [z["mean"] for z in per if z["limit"] == lim and z["plan"] == label]
                )

            delta = rows(main) - rows(other)
            boots = (
                np.random.default_rng(281226)
                .choice(delta, size=(50000, len(delta)))
                .mean(1)
            )
            lo, hi = np.quantile(boots, [0.025, 0.975])
            diffs.append(
                dict(
                    limit=lim,
                    method=main,
                    against=other,
                    wins=int((delta < -1e-8).sum()),
                    ties=int((abs(delta) <= 1e-8).sum()),
                    losses=int((delta > 1e-8).sum()),
                    mean=delta.mean(),
                    low=lo,
                    high=hi,
                )
            )
    write("test_paired.csv", diffs)

    def avg(plan, key):
        return np.mean([r[key] for r in per if r["limit"] == 160 and r["plan"] == plan])

    gates = {
        h: bool(avg("proposal", h) <= avg("original", h) + tol + 1e-10)
        for h, tol in [("queries", 0.1), ("failed", 0), ("large", 0)]
    }
    gates.update(
        mean=bool(diffs[0]["mean"] < 0),
        wins=diffs[0]["wins"] >= 5,
        losses=diffs[0]["losses"] <= 5,
    )
    selected = "proposal" if all(gates.values()) else "original"
    result = dict(choice=selected, config=plans_final()[selected], checks=gates)
    Path("decision.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    attribution(test, "test", [5, 10])
    decide(evaluate(test, plans_final(), "test"))
