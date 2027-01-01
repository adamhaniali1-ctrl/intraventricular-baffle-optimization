from summary65 import *

faces = None
g = rows("S1_targets")
payload = {}
zlist = []
dl = []
keys = []
for r in g:
    k = r["study"]
    n, j = r["design"].split("/")
    t = config(k)[1]
    amp = float(
        next(a for a in rows("designs") if a["key"] == k and a["id"] == r["design"])[
            "height_scale"
        ]
    )
    x, y, f, seam, z, d = design(k, int(n), j, 8, amp, t)
    v, tri = wall(field(k), 8)
    if faces is None:
        payload.update(xy=v[:, :2], faces=tri)
        faces = tri
    assert np.allclose(x[:, 2] - z, v[:, 2]) and np.array_equal(faces, tri)
    payload["wall_" + k] = v[:, 2]
    payload["wall_alt_" + k] = v[:, 2] + d
    payload["inlet_" + k] = mapped(k)[0]
    keys.append(k + "|" + r["design"])
    zlist.append(z)
    dl.append(y[:, 2] - v[:, 2] - d)
assert (
    len(set(keys)) == 102
    and np.min(zlist) > -1.0e-9
    and np.min(dl) > -1.0e-9
    and np.max(zlist) < 6
    and np.max(dl) < 6
)
np.savez_compressed(
    "S1_geometry.npz",
    **payload,
    gap=np.stack(zlist),
    gap_alt=np.stack(dl),
    ids=np.array(keys)
)
print(len(keys), np.stack(zlist).shape)
