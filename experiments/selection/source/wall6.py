from simulate_pool import *

if __name__ == "__main__":
    jobs = [
        (
            a["study"],
            int(a["rail"]),
            a["source"],
            float(a["taper"]),
            float(a["amplitude"]),
            1,
            D,
            s,
            [0],
            "stress",
        )
        for a in rows("freshD")
        for D, s in [(4, "A"), (3, "B")]
    ]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(run, jobs))
