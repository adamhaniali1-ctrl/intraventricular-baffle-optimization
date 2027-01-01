from dual import *

for group in __import__("sys").argv[1:]:
    d = dict(np.load(group + ".npz"))
    for k in studies:
        p = d[k + "_score"].copy()
        p[:, :, 1] = 0.75 * p[:, :, 1] + 0.25 * d[k + "_grid"][:1, :, 1]
        d[k + "_simple75"] = p
    np.savez_compressed(group + ".npz", **d)
