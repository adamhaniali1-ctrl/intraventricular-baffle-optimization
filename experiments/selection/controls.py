from dual import *

for group in ["original", "new", "freshB"]:
    d = dict(np.load(group + ".npz"))
    for k in studies:
        p = d[k + "_score"].copy()
        p[:, :, 1] = 0.75 * p[:, :, 1] + 0.25 * d[k + "_grid"][:1, :, 1]
        d[k + "_simple75"] = p
    np.savez_compressed(group + ".npz", **d)
    out = []
    for k in studies:
        c, y, b = load(group, k, "simple75")
        t, f, g = audit(c, y, b, "greedy")
        out.extend([dict(study=k, **i) for i in g])
    write(group + "_control.csv", out)
    print(
        group,
        np.mean([[j["exact"], j["avg"], j["hit"]] for j in out if j["budget"] == 4], 0),
    )
