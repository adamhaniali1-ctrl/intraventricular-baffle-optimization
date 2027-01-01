from rim6 import *


def make():
    rankings = list(csv.DictReader(open("ranked.csv")))
    models = {}
    for k in studies:
        v, t = wall(field(k))
        items = {}
        for a in rankings:
            if a["key"] != k:
                continue
            j = a["id"]
            f, loop, z = lift(v, t, plans(k)[j])
            rr = json.load(open(f"fluid/{k}-{j}-4.json"))
            items[j] = dict(
                **a,
                z=z.round(6).tolist(),
                loop=loop.tolist(),
                runs=[
                    {h: r.get(h) for h in ("margin", "buffer", "pressure", "status")}
                    for r in rr
                ],
            )
        rims = mapped(k)
        zz = [sample(v[:, 2], q[:, 0].clip(0, 14), q[:, 1].clip(0, 14)) for q in rims]
        rims[:, :, 2] = zz
        models[k] = dict(
            base=v[:, 2].round(6).tolist(),
            items=items,
            rims=rims.round(6).tolist(),
            meta=data(k)[1],
        )
    payload = dict(models=models, xy=v[:, :2].tolist(), t=t.ravel().tolist())
    s = Path("base/viewer.html").read_text()
    f = s[s.index("function draw()") : s.index(" let slice=Array")]
    f = f.replace("model.designs.flat()", "[patch]").replace(
        "Math.abs(x-3)<1.5&&Math.abs(y-7-shift)<1.5", "false"
    )
    g = s[s.index("let last=null;") : s.index("canvas.onwheel=")]
    js = (
        Path("view.html")
        .read_text()
        .replace(
            "/*DATA*/", json.dumps(payload, separators=(",", ":"), allow_nan=False)
        )
        .replace("/*RENDER*/", f)
        .replace("/*HANDLERS*/", g)
    )
    Path("public").mkdir(exist_ok=True)
    Path("public/Baffle-Stage-6.html").write_text(js)


if __name__ == "__main__":
    make()
