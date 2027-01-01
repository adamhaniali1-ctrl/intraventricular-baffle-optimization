from benchmark import *


def strategies():
    return {
        "refit": spec("graph", "gain1", cal="gp"),
        "original": spec("frozen", "both"),
        "refitOldPolicy": spec("graph", "both"),
        "frozenNewPolicy": spec("frozen", "gain1", cal="gp"),
        "linear": spec("simple75", "gain1", cal="gp"),
        "linear4": spec("simple75", "ei", cal="gp"),
        "linear5": spec("simple75", "always_ei", cal="gp"),
        "scalar": spec("simple", "gain1", cal="gp"),
        "refit4": spec("graph", "ei", cal="gp"),
        "refit5": spec("graph", "always_ei", cal="gp"),
        "original4": spec("frozen"),
        "original5": spec("frozen", "five"),
        "ledger": spec("sum_local", "gain1", cal="gp"),
        "ledger4": spec("sum_local", "ei", cal="gp"),
        "refitLocal": spec("graph", "gain1"),
        "refitAlarm": spec("graph", "gain1", cal="gp", alarm=True),
        "frozenLinear": spec("frozenSimple", "both"),
        "linearOld": spec("simple75", "both"),
        "geometryTuned": spec("simple75", "tuned"),
    }


def freeze(per):
    differences = []
    for lim in (160, 125):
        for subgroup, ids in [("all", rep), ("bank", rep[:6]), ("new", rep[6:])]:
            pairs = [("refit", t) for t in strategies() if t != "refit"] + [
                ("refit4", "linear4"),
                ("refit5", "linear5"),
                ("original", "frozenLinear"),
                ("original", "linearOld"),
                ("original", "geometryTuned"),
            ]
            for a, b in pairs:

                def av(p, key="mean"):
                    return np.array(
                        [
                            v[key]
                            for v in per
                            if v["plan"] == p and v["limit"] == lim and v["k"] in ids
                        ]
                    )

                d = av(a) - av(b)
                boot = (
                    np.random.default_rng(281226)
                    .choice(d, size=(50000, len(d)))
                    .mean(1)
                )
                lo, hi = np.quantile(boot, [0.025, 0.975])
                differences.append(
                    dict(
                        limit=lim,
                        group=subgroup,
                        plan=a,
                        against=b,
                        wins=int((d < -1.0e-8).sum()),
                        ties=int((abs(d) < 1.0e-8).sum()),
                        losses=int((d > 1.0e-8).sum()),
                        mean=d.mean(),
                        lower=lo,
                        upper=hi,
                        cost=(av(a, "queries") - av(b, "queries")).mean(),
                        large=(av(a, "large") - av(b, "large")).mean(),
                        failed=(av(a, "failed") - av(b, "failed")).mean(),
                    )
                )
    write("rep_paired.csv", differences)
    q = differences[0]
    gates = dict(
        mean=bool(q["mean"] < 0),
        wins=q["wins"] >= 7,
        large=bool(q["large"] <= 1.0e-10),
        cost=bool(q["cost"] <= 0.10 + 1.0e-10),
        miss=bool(q["failed"] <= 1.0e-10),
    )
    pick = "refit" if all(gates.values()) else "original"
    config = dict(
        revision="2026-12-28",
        name=pick,
        criteria=gates,
        settings=strategies()[pick],
        neural_seeds=[27, 43, 71],
        train_examples=120 if pick == "refit" else 102,
        shortlist_fraction=0.01,
        pressure_units="nominal fixture units",
        minimum_candidates=5,
    )
    Path("frozen.json").write_text(json.dumps(config, indent=2))
    print(config)


if __name__ == "__main__":
    attribution(rep, "rep", [10])
    freeze(evaluate(rep, strategies(), "rep"))
