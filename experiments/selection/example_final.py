"""Run the frozen research selector against stored measurements. No clinical inputs."""

from selector_final import *
from final_data import maps, target
from geometry import x, y, inside
import argparse


def example(k, cap):
    d = maps(k)
    cut = lambda z: z[-(112**2) :].reshape(112, 112)
    ids = [f"{k:03}-{j:02}" for j in range(24)]
    c = prepare(
        ids,
        cut(d["wall"][:, 2]),
        [cut(z) for z in d["gap"]],
        inside(x, y, d["inlet"][:, :2]),
    )

    def observe(name):
        i = ids.index(name)
        a, b = [target(k, i, s) for s in "AB"]
        return Record(a["value"], b["value"], [a["profile"], b["profile"]])

    result = run(c, cap, observe)
    for key, value in result["measured"].items():
        print(
            key,
            "A",
            round(value.A, 5),
            "B",
            round(value.B, 5),
            "peak sections",
            np.argmax(value.shares, axis=1) + 1,
        )
    print(
        "Limit",
        cap,
        "Selected",
        result["nominal"],
        "Shortlist",
        result["shortlist"],
        "Status",
        result["status"],
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cap", type=float, default=0.4)
    example(32, parser.parse_args().cap)
