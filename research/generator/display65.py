from summary65 import *


def build():
    models = {}
    for row in rows("decisions65"):
        k = row["key"]
        n, t, amp = config(k)
        row.update(next((a for a in rows("numerics65") if a["key"] == k), {}))
        v, F = wall(field(k), 4)
        a, b, f, r, z, d = design(k, n, sources[k], 4, amp, t)
        g = np.load("fits/" + k + "-8.npz")
        m = g["maps"][0][g["r"]]
        q = mapped(k)
        mats = [x for x in rows("material65") if x["key"] == k]
        checks = [x for x in rows("geometry65") if x["key"] == k and x["D"] == "8"]
        W = a[:, 2] - z
        ids = (
            np.array([0, 18, 20, 21])
            if k == "034"
            else np.array([0, int(np.argmin(g["margin"]))])
        )
        rims = q[ids].copy()
        for Q in rims:
            Q[:, 2] = sample(W, Q[:, 0], Q[:, 1])
        movement = np.stack([sample(d, Q[:, 0], Q[:, 1]) for Q in rims])
        models[k] = dict(
            row=row,
            base=W.round(6).tolist(),
            delta=d.round(6).tolist(),
            lift=z.round(6).tolist(),
            move=(b[:, 2] - a[:, 2]).round(6).tolist(),
            pattern=m.round(6).tolist(),
            loop=r.tolist(),
            material=mats,
            checks=checks,
            rims=rims.round(6).tolist(),
            rimChange=movement.round(6).tolist(),
            names=[data(k)[1][h]["name"] for h in ids],
        )
    payload = dict(models=models, xy=a[:, :2].tolist(), t=F.ravel().tolist())
    s = Path("base/viewer.html").read_text()
    f = s[s.index("function draw()") : s.index(" let slice=Array")]
    f = (
        f.replace("model.designs.flat()", "[patch]")
        .replace("Math.abs(x-3)<1.5&&Math.abs(y-7-shift)<1.5", "false")
        .replace("'#fff9dc',1.7", "'#ffe39c',2.3")
    )
    g = s[s.index("let last=null;") : s.index("canvas.onwheel=")]
    out = (
        Path("view65.html")
        .read_text()
        .replace(
            "/*DATA*/", json.dumps(payload, separators=(",", ":"), allow_nan=False)
        )
        .replace("/*RENDER*/", f)
        .replace("/*HANDLERS*/", g)
    )
    dest = Path("preview65")
    dest.mkdir(exist_ok=True)
    (dest / "Baffle-Stage-6.5.html").write_text(out)


if __name__ == "__main__":
    build()
