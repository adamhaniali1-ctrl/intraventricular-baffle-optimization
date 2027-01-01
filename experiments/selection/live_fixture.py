"""Run the real reduced-domain solver on demand, with no simulation answer table."""

import argparse, os, sys, json
from dataclasses import asdict
from selector_final import prepare, Record, run, ROOT
from final_data import maps, rep
from geometry import x, y, inside


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wall", type=int, choices=rep, default=32)
    parser.add_argument("--cap", type=float, default=0.4)
    parser.add_argument("--four", action="store_true")
    parser.add_argument("--recheck", action="store_true")
    parser.add_argument("--out", default="live_result.json")
    args = parser.parse_args()
    k = args.wall
    out = (ROOT / args.out).resolve()
    if out.exists():
        raise FileExistsError("Choose a new --out to preserve the prior run")
    d = maps(k)
    cut = lambda z: z[-(112**2) :].reshape(112, 112)
    ids = [f"{k:03}-{j:02}" for j in range(24)]
    c = prepare(
        ids,
        cut(d["wall"][:, 2]),
        [cut(z) for z in d["gap"]],
        inside(x, y, d["inlet"][:, :2]),
    )
    # The original solver uses a separate local module also named geometry.
    # Keep solver imports in an isolated child with source as its working directory.
    import subprocess

    def solve(mode):
        def call(name):
            code = """import sys,json
from flow_final import run
k,j,mode=sys.argv[1:]
pair=[run((k,int(j),s,mode),live=True) for s in 'AB']
print(json.dumps([pair[0]['value'],pair[1]['value'],[a['profile'] for a in pair]]))"""
            proc = subprocess.run(
                [sys.executable, "-c", code, f"{k:03}", str(ids.index(name)), mode],
                cwd=ROOT / "source",
                text=True,
                check=True,
                stdout=subprocess.PIPE,
            )
            r = Record(*json.loads(proc.stdout))
            print(name, mode, round(r.A, 5), round(r.B, 5), flush=True)
            return r

        return call

    checks = (
        {"redraw": solve("redraw"), "fine": solve("fine")} if args.recheck else None
    )
    result = run(
        c, args.cap, solve("rep"), max_nominal=4 if args.four else 5, repeat=checks
    )
    with out.open("x") as f:
        json.dump(result, f, default=asdict, indent=2)
    print(result["nominal"], result["status"], result["route_solves"], "route solves")


if __name__ == "__main__":
    main()
