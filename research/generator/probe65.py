from rim6 import *
from flatten import unfold
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve


def adapt(k, j, D=4, mode=1):
    v, t = wall(field(k), D)
    raw = wall(field(np.load("tiles/" + k + ".npz")["raw"]), D)[0]
    f, r, z = lift(v, t, plans(k)[j], passes=int(D**2 / 4))
    size = len(v)
    e = np.concatenate([f[:, [i, (i + 1) % 3]] for i in range(3)])
    a, b = e.T
    walk = coo_matrix((np.ones(len(a)), (a, b)), shape=(size, size)).tocsr()
    # Scale the roof displacement using the seam, subject to an obstacle.
    delta = raw[:, 2] - v[:, 2]
    inside = np.flatnonzero(z > 0)
    L = (
        coo_matrix(
            (np.bincount(a, minlength=size), (np.arange(size), np.arange(size))),
            shape=(size, size),
        ).tocsr()
        - walk
    )
    movement = delta.copy()
    movement[inside] = spsolve(L[inside, :][:, inside], -L[inside, :][:, r] @ delta[r])
    j0 = movement.copy()
    movement[inside] = np.maximum(movement[inside], delta[inside] - 0.85 * z[inside])
    if mode == 0:
        movement = delta
    x = v.copy()
    x[:, 2] += z
    y = x.copy()
    y[:, 2] += movement
    return x, y, f, r, z, delta


def levels(x, y, f):
    a, b, c = x[f].transpose(1, 0, 2)
    u = b - a
    w = c - a
    L = np.linalg.norm(u, axis=1)
    X = (u * w).sum(1) / L
    Y = np.linalg.norm(np.cross(u, w), axis=1) / L
    r, s, t = y[f].transpose(1, 0, 2)
    P = (s - r) / L[:, None]
    Q = (t - r - X[:, None] * P) / Y[:, None]
    sv = np.linalg.svd(np.stack([P, Q], axis=-1), compute_uv=False)
    return sv[:, 0] / sv[:, 1], sv


if __name__ == "__main__":
    for k, j in [("000", "B3"), ("025", "C103"), ("034", "C024"), ("035", "C092")]:
        x, y, f, r, z, d = adapt(k, j)
        A, B, _ = unfold(x, f, r)
        I, V, _ = unfold(y, f, r)
        w = levels(x, y, f)[0]
        print(
            k,
            "K",
            A["Kmax"],
            I["Kmax"],
            "scale",
            A["strain_proxy"],
            I["strain_proxy"],
            "violations",
            sum(w > 1.08**2),
            w.max(),
            "locations",
            x[f[np.argsort(-w)[:4]]].mean(1)[:, :2].round(2).tolist(),
        )
        rr = np.roll(r, 1)
        lv = np.linalg.norm((x[r] - x[rr]), axis=1) / np.linalg.norm(
            (y[r] - y[rr]), axis=1
        )
        print(
            "edge",
            lv.min(),
            lv.max(),
            "max nominal dist",
            np.abs(d[r]).max(),
            "movement",
            np.max(abs((y - x)[z > 0, 2])),
        )
