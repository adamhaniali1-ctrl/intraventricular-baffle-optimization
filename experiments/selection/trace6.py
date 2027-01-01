import sweep5 as sw, policy, numpy as np


def run():
    out = []
    for g in ["original", "new", "freshB"]:
        for k in ["000", "025", "035"]:
            c, y, b = sw.load(g, k, "net75")
            worst = max(sw.audit(c, y, b, "greedy")[1], key=lambda t: t["extra"] or 0)
            cap = (worst["lo"] + worst["hi"]) / 2 * b
            p, s, _, w = policy.run(c, cap, lambda i: y[i], "greedy")
            j = c.ids.index(worst["opt"])
            print(
                g,
                k,
                round(worst["extra"] or 0, 2),
                round(cap / b, 4),
                c.ids[j],
                np.round(y[j], 4),
                "B/cap",
                round(y[j, 1] / cap, 3),
                "pred A/actual, B/cap, rank A",
            )
            for l in [1, 2, 3]:
                mu, sigma = policy.estimate(c, p[:l], s[:l], True)
                a, z = np.exp(mu[j])
                print(
                    " ",
                    round(a / y[j, 0], 2),
                    round(z / cap, 3),
                    int((mu[:, 0] < mu[j, 0]).sum() + 1),
                    c.ids[p[l]],
                    np.round(y[p[l]], 4),
                )
                out.append(
                    dict(
                        pool=g,
                        study=k,
                        **worst,
                        step=l + 1,
                        cap=cap,
                        opt_A=y[j, 0],
                        opt_B=y[j, 1],
                        pred_opt_A=a,
                        pred_opt_B=z,
                        tested=c.ids[p[l]],
                        tested_A=y[p[l], 0],
                        tested_B=y[p[l], 1]
                    )
                )
    sw.write("diagnosis6.csv", out)


if __name__ == "__main__":
    run()
