from summary65 import *
import time


def run(job):
    k, n, j, t, amp, beta, D, side, sc, tag = job
    path = Path("runs") / f"{k}-{n}-{j}-{beta}-{D}-{side}.json"
    if path.exists():
        return
    start = time.monotonic()
    try:
        record = solve65(job)[0]
    except (ValueError, AssertionError, ArithmeticError) as e:
        record = dict(
            key=k,
            rail=n,
            source=j,
            taper=t,
            amp=amp,
            wall=beta,
            D=D,
            side=side,
            tag=tag,
            passed=False,
            reason=repr(e),
        )
    record["runtime"] = time.monotonic() - start
    path.write_text(json.dumps(record, default=float))


def batch(records, walls, tag, workers=4):
    jobs = []
    Path("runs").mkdir(exist_ok=True)
    for beta in walls:
        for D, side in [(4, "A"), (3, "B"), (6, "A"), (4, "B")]:
            for rec in records:
                k = rec["key"]
                n, t, a = config(k)
                jobs.append(
                    (
                        k,
                        int(rec.get("rail", n)),
                        rec["source"],
                        t,
                        float(rec["amplitude"]),
                        beta,
                        D,
                        side,
                        [0],
                        tag,
                    )
                )
    with ProcessPoolExecutor(workers) as ex:
        list(ex.map(run, jobs))


if __name__ == "__main__":
    batch([r for r in rows("accepted65") if r["screen"] == "True"], [0, 1], "original")
