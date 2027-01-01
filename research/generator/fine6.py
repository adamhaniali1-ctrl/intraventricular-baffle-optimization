from solve6 import *


def compare():
    jobs = []
    for k in studies:
        cap = min(float(r["other"]) for r in old(k) if r["id"][0] == "B")
        seen = []
        for f in sorted(Path("fluid").glob(k + "-*-4.json")):
            z = json.load(open(f))
            j = z[0]["id"]
            b = next((float(r["other"]) for r in old(k) if r["id"] == j), None)
            if b is None:
                b = json.load(open(str(f).replace("-4.json", "-B.json")))["core"]
            if b <= cap and all(r["passed"] for r in z):
                seen.append((j, z[0]["pressure"], max(r["pressure"] for r in z)))
        if seen:
            for j in sorted(set([min(seen, key=lambda a: a[i])[0] for i in (1, 2)])):
                jobs.append((k, j, 6, list(range(23))))
    return jobs


if __name__ == "__main__":
    print(compare(), flush=True)
    run(compare())
