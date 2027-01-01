from benchmark import *


def study():
    slots = list(range(1, 24, 2))
    results = []
    alerts = []
    sensitivity = []
    for k in test[:4]:
        y0 = outcomes(k, slots)
        for scene in ["test", "redraw", "fine", "fast"]:
            y = outcomes(k, slots, scene)
            tv = 0.5 * abs(
                local(k, slots)
                - np.array(
                    [[target(k, j, s, scene)["profile"] for s in "AB"] for j in slots]
                )
            ).sum(-1)
            for i, j in enumerate(slots):
                sensitivity.append(
                    dict(
                        k=k,
                        j=j,
                        scenario=scene,
                        A=y[i, 0],
                        B=y[i, 1],
                        moveA=abs(y[i, 0] / y0[i, 0] - 1),
                        moveB=abs(y[i, 1] / y0[i, 1] - 1),
                        tvA=tv[i, 0],
                        tvB=tv[i, 1],
                    )
                )
            for m, cal, pol in [("graph", "gp", "gain1"), ("frozen", "local", "both")]:
                c = restrict(predict(k, m)[0], slots)
                anchor = c.anchor
                for pct in range(100, 161):
                    cap = y0[anchor, 1] * pct / 100
                    t = search(c, cap, lambda i: y0[i], pol, cal)
                    win = t.selected
                    near = [
                        j
                        for j in t.picks
                        if y0[j, 1] <= cap and y0[j, 0] <= y0[win, 0] * 1.01
                    ]
                    opt = lambda a: min(
                        [i for i in range(len(a)) if a[i, 1] <= cap],
                        key=lambda i: a[i, 0],
                        default=None,
                    )
                    o = opt(y0)
                    alt = opt(y)
                    if scene != "fast":
                        results.append(
                            dict(
                                k=k,
                                model=m,
                                scenario=scene,
                                pct=pct,
                                cap=cap,
                                viable=int(alt is not None),
                                switched="" if alt is None else int(o != alt),
                                lost=int(y[win, 1] > cap),
                                regret=(
                                    100 * (y[win, 0] / y[alt, 0] - 1)
                                    if y[win, 1] <= cap
                                    else ""
                                ),
                                near=len(near),
                                rescue=int(
                                    y[win, 1] > cap
                                    and any(y[i, 1] <= cap for i in near)
                                ),
                            )
                        )
                # Compare intervals on identical query histories. Caps scale from the new reference in each regime.
                for pct in (100, 115, 130, 145, 160):
                    cap = y[anchor, 1] * pct / 100
                    t = search(c, cap, lambda i: y[i], pol, cal)
                    for n in [0, 1, 3, 4]:
                        if pct != 100 and n < 2:
                            continue
                        p = t.picks[:n]
                        s = t.seen[:n]
                        mu, sd = forecast(c, p, s, cal)
                        ix = [i for i in range(12) if i not in p]
                        err = abs(np.log(y[ix]) - mu[ix])
                        for alarm in (0, 1):
                            factor = t.alarms[n - 1] if n and alarm else np.ones(2)
                            rad = 1.645 * sd[ix] * factor
                            for j in range(2):
                                alerts.append(
                                    dict(
                                        k=k,
                                        scenario=scene,
                                        model=m,
                                        pct=pct,
                                        n=n,
                                        alarm=alarm,
                                        side="AB"[j],
                                        scale=factor[j],
                                        coverage=np.mean(err[:, j] <= rad[:, j]),
                                        width=2 * rad[:, j].mean(),
                                        score=(2 * rad + 20 * np.maximum(err - rad, 0))[
                                            :, j
                                        ].mean(),
                                    )
                                )
    write("stress_cases.csv", results)
    write("stress_bands.csv", alerts)
    write("stress_sensitivity.csv", sensitivity)
    for s in ["test", "fine", "redraw", "fast"]:
        q = [v for v in sensitivity if v["scenario"] == s]
        print(
            s,
            "median movement A B, profiles",
            *(
                round(np.median([v[h] for v in q]), 4)
                for h in ["moveA", "moveB", "tvA", "tvB"]
            )
        )
        for m in ["graph", "frozen"]:
            q = [v for v in results if v["scenario"] == s and v["model"] == m]
            if q:
                print(
                    m,
                    "viable, switched, lost, rescue",
                    *(
                        sum(v[h] or 0 for v in q)
                        for h in ("viable", "switched", "lost", "rescue")
                    )
                )
            for a in [0, 1]:
                q = [
                    v
                    for v in alerts
                    if v["model"] == m
                    and v["scenario"] == s
                    and v["n"] == 1
                    and v["alarm"] == a
                ]
                print(
                    m,
                    a,
                    "after 1",
                    *(
                        round(np.mean([v[h] for v in q]), 4)
                        for h in ["coverage", "width", "score"]
                    )
                )


if __name__ == "__main__":
    study()
