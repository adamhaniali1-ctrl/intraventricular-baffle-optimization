"""Separate return rate, forced choice, matched count, and rejection from scoring."""

from pathlib import Path
import numpy as np, csv, sys
from judge import LIMIT, MODES, choose
from build_selection import load
from fetch_orig import TRAIN, TEST
from evaluate_auto import case_group

RULES = ("anchor", "half", "local", "stability", *MODES)
NAMES = ("anchor", "local", "half")


def write(name, head, rows):
    with open(name + ".csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head.split())
        w.writerows(rows)


def avg(xs):
    x = [float(v) for v in xs if v is not None and np.isfinite(v)]
    return float(np.mean(x)) if x else None


def read(folder):
    with open("judge_scores.csv") as f:
        scores = {
            (int(q["id"]), q["method"]): np.array(
                [float(q["anchor_score"]), float(q["local_score"])]
            )
            for q in csv.DictReader(f)
        }
    assert len(scores) == 60 * 4
    group = {}
    rows = []
    for i in TRAIN + TEST:
        examples = load(folder, i)
        v = examples[0]
        with np.load(folder / f"label{i}.npz") as d:
            err = d["errors"][0]
            rad = float(d["radius"])
        ref = np.isfinite(rad)
        g = (
            ("dev_proxy" if ref else "dev_no_proxy")
            if i in TRAIN
            else ("joint" if case_group(i).startswith("joint") else case_group(i))
        )
        valid = np.array([len(v["loop_" + k]) > 0 for k in NAMES])
        assert np.array_equal(valid[:2], v["valid"])
        gate = str(v["gate"])
        # Reconstruct the original gates at every position, including the midpoint.
        rules = {}
        base = float(v["meta"][:, :3].max(axis=0).min())
        for key in RULES:
            if key in NAMES:
                j = NAMES.index(key)
                conf = base
                threshold = False
            else:
                s = (
                    scores[i, key]
                    if key in MODES
                    else np.where(valid[:2], v["meta"][:, 5], -1.0)
                )
                assert np.array_equal(s >= 0, valid[:2])
                j = int(s[1] >= s[0])
                conf = float(s[j])
                threshold = key in MODES and conf < LIMIT
            choice = NAMES[j] if valid[j] else ""
            final = "" if gate or threshold else choice
            if key in MODES:
                assert (choose(scores[i, key], gate)[0] or "") == final
            rules[key] = dict(
                index=j,
                choice=choice,
                final=final,
                conf=conf,
                error=float(err[j]) if valid[j] and ref else None,
            )
        group[i] = dict(
            i=i,
            group=g,
            valid=valid,
            gate=gate,
            radius=rad,
            ref=ref,
            errors=err,
            rules=rules,
        )
        rows.append(
            [
                i,
                g,
                gate,
                rad if ref else None,
                *[int(x) for x in valid],
                *[e if np.isfinite(e) else None for e in err],
                *[(float(x) if x >= 0 else None) for x in scores[i, "select"]],
                rules["select"]["choice"],
                rules["select"]["final"] or "review",
                len(examples),
                sum(x["valid"].any() for x in examples),
            ]
        )
    write(
        "choices",
        "id group original_gate reference_radius_mm anchor_traced local_traced half_traced anchor_mm local_mm half_mm anchor_score local_score forced selected examples usable_windows",
        rows,
    )
    return group


def evaluate(group):
    stats = []
    ranks = []
    equality = []
    controls = []
    screen = []
    for g in dict.fromkeys(x["group"] for x in group.values()):
        a = [x for x in group.values() if x["group"] == g]
        ref = a[0]["ref"]
        for name in RULES:
            ret = [x for x in a if x["rules"][name]["final"]]
            overlap = [x for x in ret if x["rules"]["local"]["final"]]

            def err(x):
                return x["rules"][name]["error"]

            stats.append(
                [
                    g,
                    name,
                    len(a),
                    len(ret),
                    sum(x["rules"][name]["final"] == "anchor" for x in ret),
                    avg(err(x) for x in ret),
                    sum(err(x) <= x["radius"] for x in ret) if ref else None,
                    len(overlap),
                    avg(err(x) for x in overlap),
                    avg(x["errors"][1] for x in overlap),
                ]
            )
        if not ref:
            continue
        for stage in ("gated", "before_gate"):
            endpoints = [
                x
                for x in a
                if (stage == "before_gate" or not x["gate"]) and x["valid"][:2].all()
            ]
            pool = [x for x in endpoints if x["valid"][2]]
            # No model may change the analyzed subset here.
            for subset, tag in [(endpoints, "two"), (pool, "three")]:
                if not subset:
                    continue

                def best(x):
                    return min(x["errors"][:2])

                for name in RULES:
                    if name == "half" and tag == "two":
                        continue

                    def e(x):
                        return x["rules"][name]["error"]

                    ranks.append(
                        [
                            g,
                            stage,
                            tag,
                            name,
                            len(subset),
                            avg(e(x) for x in subset),
                            avg(best(x) for x in subset),
                            avg(e(x) - best(x) for x in subset),
                            sum(e(x) <= best(x) + 1.0e-8 for x in subset),
                            sum(e(x) < x["errors"][1] - 1e-8 for x in subset),
                        ]
                    )
            if stage == "gated" and pool:
                k = sum(bool(x["rules"]["select"]["final"]) for x in pool)
                for n in sorted(set([k, (len(pool) + 1) // 2, len(pool)])):
                    for key in RULES:
                        top = sorted(
                            pool, key=lambda x: (-x["rules"][key]["conf"], x["i"])
                        )[:n]
                        equality.append(
                            [
                                g,
                                key,
                                len(pool),
                                k,
                                n,
                                avg(x["rules"][key]["error"] for x in top),
                                " ".join(str(x["i"]) for x in top),
                            ]
                        )
            for name in MODES:
                ok = [x for x in endpoints if min(x["errors"][:2]) <= x["radius"]]
                bad = [x for x in endpoints if min(x["errors"][:2]) > x["radius"]]
                screen.append(
                    [
                        g,
                        stage,
                        name,
                        len(ok),
                        sum(x["rules"][name]["conf"] < LIMIT for x in ok),
                        len(bad),
                        sum(x["rules"][name]["conf"] < LIMIT for x in bad),
                    ]
                )
            if endpoints:
                for other in ("local", "stability", "uniform", "absolute", "meta"):
                    d = np.array(
                        [
                            x["rules"]["select"]["error"] - x["rules"][other]["error"]
                            for x in endpoints
                        ]
                    )
                    bounds = np.percentile(
                        np.random.default_rng(453).choice(d, (10000, len(d))).mean(1),
                        [2.5, 97.5],
                    )
                    controls.append(
                        [
                            g,
                            stage,
                            other,
                            len(d),
                            int((d < 0).sum()),
                            int((d > 0).sum()),
                            d.mean(),
                            *bounds,
                        ]
                    )
    write(
        "returns",
        "group rule n returns anchor_returns mean_error_mm within_one_radius matched_local_n matched_rule_mm matched_local_mm",
        stats,
    )
    write(
        "forced",
        "group gate common_traces rule n mean_error_mm best_endpoint_mm excess_mm as_good_as_best beats_local",
        ranks,
    )
    write(
        "matched_counts",
        "group rule pool threshold_return_count fixed_count mean_error_mm ids",
        equality,
    )
    write(
        "rejection",
        "group gate rule has_good wrongly_rejected both_poor correctly_rejected",
        screen,
    )
    write(
        "contrasts",
        "group gate comparator n improved worsened mean_delta_mm lo hi",
        controls,
    )


if __name__ == "__main__":
    evaluate(read(Path(sys.argv[1])))
