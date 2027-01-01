"""Run against the app with python3 tests/verify.py [base URL]."""

import json, io, sys, struct, zipfile, urllib.request as net
from urllib.error import HTTPError
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1] / "engine"
base = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8796"


def fetch(path):
    with net.urlopen(base + "/api/" + path, timeout=180) as r:
        return r.read()


def verify(k):
    path = "slicer/" + k + "/"
    s = json.loads(fetch(path + "study"))
    rows = s["rows"]
    assert (
        s["study"] == k
        and len(rows) == 288
        and len(set(r["family"] for r in rows)) == 6
    )
    v = fetch(path + "volume")
    n = int(np.prod(s["shape"]))
    assert len(v) == 5 * n
    with np.load(root / "Cases" / (k + ".npz")) as z:
        assert np.array_equal(np.frombuffer(v, "<f4", n), z["scan"].ravel(order="F"))
        assert np.array_equal(
            np.frombuffer(v, "u1", n, n * 4), z["labels"].ravel(order="F")
        )
    anatomy = fetch(path + "anatomy")
    off = 0
    for i in range(10):
        nv, nt = struct.unpack_from("<II", anatomy, off)
        off += 8
        assert nv and nt and nt % 3 == 0
        assert np.isfinite(np.frombuffer(anatomy, "<f4", nv * 6, off)).all()
        off += nv * 24
        assert np.frombuffer(anatomy, "<u4", nt, off).max() < nv
        off += nt * 4
    assert off == len(anatomy)
    data = fetch(path + "catalog")
    assert len(data) == 288 * 49 * (65 * 12 + 64)
    rings = np.frombuffer(data, "<f4", 288 * 49 * 64 * 3).reshape(288, 49, 64, 3)
    assert (
        np.isfinite(rings).all()
        and (rings[:, 0] == s["rim"]).all()
        and (rings[:, -1] == s["outlet"]).all()
    )
    ref = np.array(
        json.loads((root / "Prediction" / (k + ".json")).read_text())["loop_ras_mm"]
    )
    err = np.linalg.norm(rings[0, 0] + s["origin"] - ref[:, None], axis=2).min(1).max()
    assert err < 0.0001
    assert len(np.unique(rings[:, ::3, ::4].round(3).reshape(288, -1), axis=0)) == 288
    for j, r in enumerate(rows):
        assert (
            r["id"] == j + 1
            and r["section"] == np.argmin(r["area"])
            and min(r["area"]) > 0
        )
        assert np.all(np.diff(r["pressure"]) <= 0) and r["pressure"][-1] == 0
        assert r["volume"] > 0 and 0 <= r["outside"] <= s["nSamples"]
    for a, b, rate in [(1, 288, 2), (243, 12, 40)]:
        with zipfile.ZipFile(io.BytesIO(fetch(f"review/{k}/{a}/{b}/{rate}"))) as z:
            assert z.testzip() is None and len(z.namelist()) == 12
            for f in ["Comparison.pdf", "Paper-patches.pdf"]:
                assert z.read(f).startswith(b"%PDF")
            for slot, j in zip("AB", [a, b]):
                m = z.read(f"{slot}-{j:03d}-passage.stl")
                assert len(m) == 84 + 50 * 6144
                faces = np.ndarray((6144, 3, 3), "<f4", m, 96, (50, 12, 4))
                assert np.isfinite(faces).all()
                vertices, idx = np.unique(
                    faces.reshape(-1, 3), axis=0, return_inverse=True
                )
                idx = idx.reshape(-1, 3)
                edges = np.sort(
                    np.stack([idx, np.roll(idx, 1, axis=1)], -1), -1
                ).reshape(-1, 2)
                single, counts = np.unique(edges, axis=0, return_counts=True)
                assert counts.max() == 2 and sum(counts == 1) == 128
                ends = vertices[np.unique(single[counts == 1])].astype(float)
                ref = rings[j - 1, [0, -1]].reshape(-1, 3) + s["origin"]
                assert (
                    len(ends) == 128
                    and np.linalg.norm(ends - ref[:, None], axis=2).min(1).max()
                    < 0.0001
                )
    print(
        k,
        "MRI identical, 10 surfaces, 288 distinct, max rim error mm",
        round(err, 7),
        "outside %",
        round(100 * min(r["outside"] for r in rows) / s["nSamples"], 2),
        round(100 * max(r["outside"] for r in rows) / s["nSamples"], 2),
    )


for key in ["034", "000", "025", "035"]:
    verify(key)
for path in [
    "review/034/1/999/2",
    "review/034/1/1/15",
    "review/025/2/3/99",
    "slicer/999/volume",
]:
    try:
        fetch(path)
    except HTTPError as e:
        assert e.code in [400, 404]
    else:
        raise AssertionError(path)
print("OK")
