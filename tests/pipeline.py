"""Exercise the actual planner API on the four demonstration scans."""

from urllib.request import urlopen, Request
from scipy.spatial import cKDTree
from urllib.error import HTTPError
import sys, json, numpy as np

base = (
    sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8816"
) + "/api/pipeline/"


def get(path):
    with urlopen(base + path) as req:
        return json.load(req)


for k in ("000", "025", "034", "035"):
    job = get(k)
    assert job["state"] == "ready"
    url = k + "/" + job["run"] + "/"
    r = get(url + "result")
    p = get(url + "rim")
    assert r["consistent"] and r["study"] == k and p["prediction"]["case"] == k
    assert np.shape(p["prediction"]["loop_ras_mm"]) == (64, 3)
    assert len(r["scenarios"]) == 23 and r["diagnostic"]["released_rim"] is None
    if k == "034":
        assert (
            r["flags"] == [20, 21]
            and not r["rows"]
            and not r["tested"]
            and not r["choice"]
        )
        print(k, "stopped on geometry check")
        continue
    v = np.array(get(url + "wall")["points"])
    assert len(r["rows"]) == 14
    unique = set()
    for row in r["rows"]:
        assert row["screen"] and min(row["prediction"]) > 0
        m = get(url + row["source"])
        pts = np.array(m["points"])
        f = np.array(m["faces"])
        seam = pts[m["seam"]]
        assert f.max() < len(pts) and f.min() >= 0 and np.isfinite(pts).all()
        assert np.shape(m["flat"])[1] == 2
        assert cKDTree(v).query(seam)[0].max() < 2e-6
        unique.add(pts.tobytes())
    assert len(unique) == len(r["rows"])
    t = r["tested"]
    assert len(t) in [4, 5] and len(set(s["source"] for s in t)) == len(t)
    eligible = [s for s in t if s["B"]["value"] <= r["cap"]]
    for s in t + ([r["repeat"]] if "repeat" in r else []):
        for side in "AB":
            m = s[side]
            assert (
                len(m["profile"]) == 14
                and np.isclose(sum(m["profile"]), 1)
                and m["fluxError"] < 0.001
            )
    expected = (
        min(eligible, key=lambda s: s["A"]["value"])["source"] if eligible else None
    )
    assert expected == r["choice"]
    if expected:
        assert r["review"] == (r["repeat"]["B"]["value"] > r["cap"])
    print(k, len(unique), "sheets,", len(t), "paired tests,", r["choice"], r["status"])
for req, code in [
    (
        Request(base + "025", data=b"{}", headers={"Content-Type": "application/json"}),
        403,
    ),
    (
        Request(
            base + "025",
            data=b'{"cap":-1}',
            headers={"Content-Type": "application/json", "X-Planner": "2"},
        ),
        400,
    ),
    (base + "999", 404),
    (base + "034/" + job["run"] + "/result", 404),
]:
    try:
        urlopen(req)
    except HTTPError as e:
        assert e.code == code
    else:
        raise AssertionError("Bad request accepted")
print("Pipeline verification passed")
