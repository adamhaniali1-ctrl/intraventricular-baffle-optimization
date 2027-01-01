from summary65 import *


def retest():
    data = json.load(open("rerun65.json"))
    jobs = []
    for cfg in decisions():
        for b in (0, 1):
            worst = max(
                (
                    t
                    for t in data
                    if t["key"] == cfg[0] and t["wall"] == b and t["D"] == 6
                ),
                key=lambda t: t["value"],
            )
            jobs.append((*cfg, b, 8, "A", sorted({0, worst["index"]}), "resolution"))
    run65(jobs, "resolution65")


def order(a, b):
    if not all(np.isfinite([*a, *b])):
        return "invalid"
    if max(a) < min(b):
        return "first"
    if max(b) < min(a):
        return "second"
    return "unresolved"


def review():
    data = json.load(open("rerun65.json"))
    check = json.load(open("resolution65.json"))
    results = []
    for row in check:
        k, b, i = row["key"], row["wall"], row["index"]
        assert row["passed"]
        p = [
            next(
                a["value"]
                for a in data
                if a["key"] == k
                and a["wall"] == b
                and a["side"] == "A"
                and a["D"] == D
                and a["index"] == i
            )
            for D in (4, 6)
        ]
        results.append(
            dict(
                key=k,
                wall=b,
                index=i,
                A4=p[0],
                A6=p[1],
                A8=row["value"],
                change_46=100 * (p[1] / p[0] - 1),
                change_68=100 * (row["value"] / p[1] - 1),
            )
        )
    csvwrite("resolution65.csv", results)

    # Repeat comparison of the original unstable pair using their own data.
    def score(j):
        return [
            float(
                next(
                    a["worst"] for a in rows(name) if a["key"] == "000" and a["id"] == j
                )
            )
            for name in ("ranked", "fine")
        ]

    a = score("B3")
    b = score("C034")
    Path("order65.json").write_text(
        json.dumps(dict(key="000", B3=a, C034=b, decision=order(a, b)))
    )


if __name__ == "__main__":
    retest()
    review()
