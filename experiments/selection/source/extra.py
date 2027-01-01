from simulate_pool import *
from enumerate_pool import valid_keys, far


def additional(k):
    pool = rows(k + "-screen")
    # Spread subset first, away from the original seam. Do not use pressure at selection.
    g = [
        a
        for a in pool
        if a["pattern"] == a["spread"] == "True" and a["fixed"] == "False"
    ]
    if len(g) < 2:
        raise ValueError("too few candidates")
    idx = [int(a["idx"]) for a in g]
    D = np.load(k + "-D.npy")[np.ix_(idx, idx)]
    sel = far(D, np.argmin([float(a["proxyA"]) for a in g]))[:20]
    chosen = [g[i] for i in sel]
    assert np.min((D + np.eye(len(g)))[np.ix_(sel, sel)]) >= 0.1
    return chosen


def main():
    for k in valid_keys:
        # Can run concurrently with screen_pool after all spread rows have appeared.
        count = int(
            next(
                a["separated"]
                for a in rows("packing")
                if a["key"] == k and float(a["distance"]) == 0.10
            )
        )
        while not Path(k + "-screen.csv").exists() or len(rows(k + "-screen")) < count:
            time.sleep(3)
        a = additional(k)
        print(k, len(a), flush=True)
        csvwrite(k + "-extra.csv", a)
        jobs = [
            (
                k,
                int(i["rail"]),
                i["source"],
                float(i["taper"]),
                float(i["amplitude"]),
                0,
                D,
                s,
                [0],
                "expanded",
            )
            for i in a
            for D, s in [(4, "A"), (3, "B")]
        ]
        with ProcessPoolExecutor(2) as ex:
            list(ex.map(run, jobs))


if __name__ == "__main__":
    main()
