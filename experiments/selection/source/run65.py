from flow65 import *


def config(k):
    if k == "034":
        return 0, 1, 1.0
    a = next(
        r
        for r in csv.DictReader(open("wide65.csv"))
        if r["key"] == k and r["ok"] == "True" and float(r["area"]) >= 9
    )
    return int(a["n"]), float(a["taper"]), float(a["amp"])


def preflight(k):
    q = mapped(k)
    return np.array(
        [
            np.min(
                np.minimum.reduce([s[:, 0], 14 - s[:, 0], s[:, 1], 14 - s[:, 1]])
                - abs(s[:, 2])
            )
            for s in q
        ]
    )


def decisions():
    for k in studies:
        if np.min(preflight(k)) <= 0:
            continue
        n, t, amp = config(k)
        assert min(margin(railset(k)[n], q) for q in mapped(k)) > 0
        yield k, n, sources[k], t, amp


if __name__ == "__main__":
    jobs = []
    for D, side in [(3, "B"), (4, "B"), (4, "A"), (6, "A")]:
        for b in [0, 1]:
            for cfg in decisions():
                jobs.append(
                    (*cfg, b, D, side, [0] if side == "B" else list(range(23)), "final")
                )
    run65(jobs, "rerun65")
