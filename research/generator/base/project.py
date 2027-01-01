"""Constrained projection of free graph partitions to constructible chart disks.
A design is generated from one complete station path, never independent slices."""

from unmix import *
from itertools import product
from pathlib import Path


def library(h, x):
    # l,r are index limits, rails lie at l-.5,r+.5.
    if x in (0, 14):
        choices = [(4, 10, 0)]
    elif x in (1, 13):
        choices = [(4, 10, H) for H in [1, 1.5, 2]]
    else:
        choices = list(product(range(2, 7), range(8, 13), np.arange(1, 4.51, 0.5)))
    plan = np.array(choices, float)
    l, r, H = plan.T
    y = np.arange(15)
    u = np.clip((y[None, :] - l[:, None] + 0.5) / (r - l + 1)[:, None], 0, 1)
    rise = 4 * H[:, None] * u * (1 - u)
    mask = rise[:, :, None] > np.arange(6) + 0.5
    ok = ~np.any(
        (mask & h.lockB.reshape(h.shape)[x]) | (~mask & h.lockA.reshape(h.shape)[x]),
        axis=(1, 2),
    )
    if 2 <= x <= 4:
        ok &= (l <= 3) & (r >= 11)
    if x == 5:
        ok &= (l <= 4) & (r >= 10)
    if 6 <= x <= 8:
        ok &= l >= 5
    if 10 <= x <= 12:
        ok &= (l <= 5) & (r >= 9)
    return plan[ok], mask[ok].reshape(ok.sum(), 90)


def paths(h, seeds, names, guided=True):
    # Each search request has its own height allowance, resource prices and cut.
    # All prices are for exploration. None decide the final winner.
    params = list(product([2.0, 3.0, 4.5], [0.0, 1.0], [0.0, 1.0], [0.0, 1.0]))
    P = np.repeat(np.asarray(params), len(seeds), 0)
    cap, emphasis, ends, light = P.T
    ns = len(P)
    prev = None
    back = []
    profiles = []
    for x in range(15):
        pf, mask = library(h, x)
        if not len(pf):
            return [], []
        l, r, H = pf.T
        w = r - l + 1
        profiles.append(pf)
        target = seeds[:, x].reshape(len(seeds), 90)
        diff = np.count_nonzero(mask[:, None] != target[None, :], axis=2)
        fit = (
            np.tile(diff, (1, len(params))).astype(float)
            if guided
            else np.zeros((len(pf), ns))
        )
        risk = (
            h.risk.reshape(h.shape)[x, l.astype(int), 0]
            + h.risk.reshape(h.shape)[x, r.astype(int), 0]
        )
        cost = (
            fit
            + (0.35 + light[None, :] * 0.55) * (w + H)[:, None]
            + 0.9 * risk[:, None]
        )
        if x not in [0, 14]:
            # Cubic clearance approximation for an arch. Also explore inlet and outlet heights.
            p = min(1, max(0, (x - 1.5) / 3), max(0, (12.5 - x) / 3))
            cost += np.minimum(90, 320 * p**2 / (w * H**3))[:, None] * (
                0.15 + emphasis[None, :] * 2.8
            )
            cost += (0.66 * H * w)[:, None] * (light[None, :] * 0.8)
            if x in [2, 3, 4, 10, 11, 12]:
                cost += ends[None, :] * 24 / (H[:, None] ** 2)
        cost[H[:, None] > cap[None, :]] = np.inf
        if x:
            delta = np.abs(pf[:, None, :] - profiles[-2][None, :, :])
            valid = (delta <= np.array([1, 1, 1.5 if x not in (1, 14) else 2])).all(2)
            links = np.sum(delta**2 * np.array([1, 1, 1.45]), 2)
            pred = np.zeros_like(cost, dtype=np.int32)
            for k in range(len(pf)):
                ids = np.flatnonzero(valid[k])
                if not len(ids):
                    cost[k] = np.inf
                    continue
                q = prev[ids] + links[k, ids, None]
                pick = np.argmin(q, axis=0)
                pred[k] = ids[pick]
                cost[k] += q[pick, np.arange(ns)]
            back.append(pred)
        prev = cost
    ids = np.flatnonzero(np.isfinite(prev[0]))
    j = np.zeros(len(ids), int)
    ans = [profiles[-1][j]]
    for x in range(13, -1, -1):
        j = back[x][j, ids]
        ans.append(profiles[x][j])
    paths = np.stack(ans[::-1], axis=1)
    _, where, inv = np.unique(
        paths.reshape(len(ids), -1), axis=0, return_index=True, return_inverse=True
    )
    info = [[] for _ in where]
    for k, i in enumerate(ids):
        info[int(inv[k])].append(
            str(names[i % len(names)]) + "@" + str(i // len(names))
        )
    return paths[where], info


def graphmask(plan):
    y = np.arange(15)[None, :]
    l, r, H = plan.T
    u = np.clip((y - l[:, None] + 0.5) / (r - l + 1)[:, None], 0, 1)
    return (
        4 * H[:, None, None] * u[:, :, None] * (1 - u[:, :, None]) > np.arange(6) + 0.5
    )


def create(key):
    h = Chamber(key)
    dest = Path("cases") / key
    pack = np.load(dest / "seeds.npz")
    p, info = paths(h, pack["masks"], pack["names"])
    q, _ = paths(h, pack["masks"][:1], pack["names"][:1], False)
    np.savez_compressed(dest / "plans.npz", plans=p, unguided=q)
    import json

    (dest / "origins.json").write_text(json.dumps(info))
    print(key, len(p), len(q), flush=True)


if __name__ == "__main__":
    from search import keys
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(3) as ex:
        list(ex.map(create, keys))
