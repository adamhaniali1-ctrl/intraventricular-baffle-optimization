from pathlib import Path
import json, csv, numpy as np


def read(name):
    return list(csv.DictReader(open(name + ".csv")))


def write(name, data):
    with open(name + ".csv", "w") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)


def main():
    candidates = read("candidates")
    for row, g, t in zip(candidates, read("geometry"), read("terminal_geometry")):
        assert (row["key"], row["j"]) == (g["key"], g["j"]) == (t["key"], t["j"])
        row.update(g)
        row.update(t)
    details = []
    summary = []
    for group, phase in [("cell", 0.5), ("cell", 0.19), ("out", 0.5)]:
        for endpoint, side, cheap, sign in [
            ("eA", "A", "full_gap", 1),
            ("A", "A", "A_gap", 1),
            ("B", "B", "B_min_area", -1),
        ]:
            D = 4 if side == "A" else 2
            try:
                for row in candidates:
                    fn = (
                        Path(group) / f"{row['key']}_{row['j']}_{side}_{D}_{phase}.json"
                    )
                    record = json.loads(fn.read_text())
                    assert record["balance"] < 1e-7 and -1e-7 < record["relgap"] < 1e-5
                    row["cubic"] = record["cost"]
            except FileNotFoundError:
                raise
            for menu in ("original", "eligible", "plus_fourth", "eligible_fourth"):
                group_detail = []
                for key in dict.fromkeys(r["key"] for r in candidates):
                    g = [
                        r
                        for r in candidates
                        if r["key"] == key
                        and (menu.endswith("fourth") or int(r["j"]) <= 3)
                        and ("eligible" not in menu or r["ok"] == "True")
                    ]
                    Y = np.array([float(r[endpoint]) for r in g])
                    for method in ("cubic", "geometry"):
                        price = np.array(
                            [
                                (
                                    r["cubic"]
                                    if method == "cubic"
                                    else sign * float(r[cheap])
                                )
                                for r in g
                            ]
                        )
                        best = np.isclose(price, price.min(), rtol=1e-9, atol=1e-12)
                        picked = "|".join(r["j"] for r, b in zip(g, best) if b)
                        hit = np.mean((Y[best] == Y.min()).astype(float))
                        cost = 100 * (np.mean(Y[best]) / Y.min() - 1)
                        group_detail.append(
                            dict(
                                grid=group,
                                phase=phase,
                                side=endpoint,
                                menu=menu,
                                method=method,
                                key=key,
                                pick=picked,
                                best=g[Y.argmin()]["j"],
                                hit=hit,
                                penalty=cost,
                            )
                        )
                details.extend(group_detail)
                for method in ["cubic", "geometry"]:
                    a = [x for x in group_detail if x["method"] == method]
                    summary.append(
                        dict(
                            grid=group,
                            phase=phase,
                            side=endpoint,
                            menu=menu,
                            method=method,
                            wins=sum(x["hit"] for x in a),
                            mean_penalty=np.mean([x["penalty"] for x in a]),
                            worst_penalty=max(x["penalty"] for x in a),
                        )
                    )
    write("comparisons", summary)
    write("selections", details)
    for r in summary:
        if r["menu"] == "eligible" or (
            r["grid"] == "cell" and r["phase"] == 0.5 and r["menu"] == "original"
        ):
            print(
                r["grid"],
                r["phase"],
                r["side"],
                r["menu"],
                r["method"],
                r["wins"],
                round(r["mean_penalty"], 2),
            )


if __name__ == "__main__":
    main()
