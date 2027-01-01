"""Fixed-wall, two-route graph. Costs are research proxies in chart units."""

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.sparse.csgraph import maximum_flow, breadth_first_order, connected_components
from scipy.ndimage import label
from search import field


def transport(n, i, j, b, r, loops=10):
    """Feasible flow for min sum r |f|^3 via dual IRLS, with a dual check."""
    assert (r > 0).all()
    row = np.r_[i, j, i, j]
    col = np.r_[i, j, j, i]
    w = 1 / np.sqrt(r)
    for it in range(loops):
        L = coo_matrix((np.r_[w, w, -w, -w], (row, col)), shape=(n, n)).tocsc()
        v = np.r_[spsolve(L[:-1, :-1], b[:-1], permc_spec="MMD_AT_PLUS_A"), 0.0]
        dv = v[i] - v[j]
        f = w * dv
        cost = np.sum(r * abs(f) ** 3)
        scale = (np.dot(b, v) / np.sum(abs(dv) ** 1.5 / np.sqrt(r))) ** 2
        gap = 1 - np.dot(b, v) * scale / cost
        if -1e-8 <= gap < 1.0e-5:
            break
        w = w**0.25 * (np.maximum(abs(dv * scale), 1.0e-18) * r) ** (-0.375)
    err = abs(np.bincount(i, f, n) - np.bincount(j, f, n) - b).sum()
    if not np.isfinite(cost + err + gap) or err > 1e-6 or gap < -1e-6:
        raise ArithmeticError((cost, gap, err))
    return cost, f, v * scale, gap


def cut(i, j, unary, weights, forceA, forceB):
    """Minimize unary dot A + sum w |A_i-A_j|. Give a conservative
    lower bound for the real objective using a uniform rounding allowance."""
    if np.any(forceA & forceB):
        raise ValueError("overlapping terminal or guard")
    n = len(unary)
    idx = np.arange(n)
    # Eliminate hard coordinates and truncate preferences that dominate all incident edges.
    inc = np.bincount(i, weights, n) + np.bincount(j, weights, n)
    u = np.clip(unary, -inc - 1e-3, inc + 1e-3)
    u[forceA] = -inc[forceA] - 1e-3
    u[forceB] = inc[forceB] + 1e-3
    scale = min(1.0e8, 5.0e8 / (np.abs(u).sum() + weights.sum() + 1e-9))
    if scale < 1.0e4:
        raise ArithmeticError("cut scaling")
    src = n
    dst = n + 1
    vals = np.r_[weights, weights, np.maximum(-u, 0), np.maximum(u, 0)]
    cap = coo_matrix(
        (
            np.rint(scale * vals).astype(np.int32),
            (np.r_[i, j, idx * 0 + src, idx], np.r_[j, i, idx, idx * 0 + dst]),
        ),
        shape=(n + 2, n + 2),
    ).tocsr()
    flow = maximum_flow(cap, src, dst)
    res = cap - flow.flow
    res.eliminate_zeros()
    mask = np.zeros(n + 2, bool)
    mask[breadth_first_order(res, src, return_predecessors=False)] = True
    x = mask[:n]
    assert x[forceA].all() and not x[forceB].any()
    score = unary[x].sum() + weights[x[i] != x[j]].sum()
    # Truncation and pinning preserve the real argmin. Rounded and exact
    # scores differ by at most half a unit per unary/edge at each labeling.
    return x, score - (n + len(i)) / scale


class Chamber:
    shape = (15, 15, 6)

    def __init__(self, key, blocked=False):
        self.key = key
        self.chart = field(key)
        x, y, z = np.indices(self.shape).reshape(3, -1)
        self.n = n = len(x)
        self.xyz = np.c_[x, y, z]
        ids = np.arange(n).reshape(self.shape)
        i, j = np.concatenate(
            [
                np.c_[
                    np.moveaxis(ids, a, 0)[:-1].ravel(),
                    np.moveaxis(ids, a, 0)[1:].ravel(),
                ]
                for a in range(3)
            ]
        ).T
        self.i = i
        self.j = j
        pts = np.c_[x, y, z + self.chart(x, y)]
        self.L = np.linalg.norm(pts[i] - pts[j], axis=1)
        self.floor = (z[i] == 0) & (z[j] == 0)
        self.lockA = (z == 0) & (
            ((abs(x - 3) <= 1) & (abs(y - 7) <= 3))
            | ((abs(x - 11) <= 1) & (abs(y - 7) <= 1))
        )
        self.lockB = (y == 0) | (y == 14) | (z == 5) | ((abs(x - 7) <= 1) & (y <= 4))
        if blocked:
            self.lockB |= x == 7
        self.risk = np.exp(-((x - 7) ** 2 + (y - 4.25) ** 2) / 3)
        self.seam = self.floor * (1 + 2 * (self.risk[i] + self.risk[j])) * self.L
        self.perim = 0.0015 + 0.003 * self.seam

        def load(a, b):
            return a / a.sum() - b / b.sum()

        self.b = [
            load(
                (abs(x - 3) <= 1) & (abs(y - 7) <= 1) & (z == 0),
                (abs(x - 11) <= 1) & (abs(y - 7) <= 1) & (z == 0),
            ),
            load(y == 0, y == 14),
        ]
        self.base = [transport(n, i, j, b, self.L, 16) for b in self.b]
        self.levels = np.linspace(0.06, 0.94, 9)

    def possible(self):
        for b, block in zip(self.b, [self.lockB, self.lockA]):
            lab = label((~block).reshape(self.shape))[0].ravel()
            if len(set(lab[b != 0])) != 1 or 0 in lab[b != 0]:
                return False
        return not np.any(self.lockA & self.lockB)

    def lambdas(self, theta):
        return np.array([theta, 1 - theta]) / np.array([t[0] for t in self.base])

    def split(self, theta, m, u):
        mass = []
        dual = []
        gaps = []
        for share, b, lam in zip((u, 1 - u), self.b, self.lambdas(theta)):
            r = self.L * 0.5 * (share[self.i] ** -m + share[self.j] ** -m)
            cost, f, v, g = transport(self.n, self.i, self.j, b, r, 10)
            energy = 0.5 * lam * self.L * abs(f) ** 3
            mass.append(
                np.bincount(self.i, energy, self.n)
                + np.bincount(self.j, energy, self.n)
            )
            dual.append(lam * v)
            gaps.append(g)
        return mass, dual, max(gaps)

    def layers(self, mass, m, repel):
        a, b = mass

        def site(u):
            return a / u**m + b / (1 - u) ** m + repel * u

        sol = []
        for low, high in zip(self.levels[:-1], self.levels[1:]):
            marginal = (site(high) - site(low)) / (high - low)
            x, _ = cut(self.i, self.j, marginal, self.perim, self.lockA, self.lockB)
            if sol and np.any(x & ~sol[-1]):
                raise ArithmeticError("non-nested cuts")
            sol.append(x)
        return self.levels[np.sum(sol, axis=0)], sol

    def bound(self, theta, dual):
        # For each hard side s the edge term is zero unless both nodes
        # lie in s. Fenchel: r |f|^3 >= 3*d*f - 2*|d|^1.5/sqrt(r).
        i, j = self.i, self.j
        A, B = [
            2 * abs(v[i] - v[j]) ** 1.5 / np.sqrt(lam * self.L)
            for v, lam in zip(dual, self.lambdas(theta))
        ]
        d = (B - A) * 0.5
        unary = np.bincount(i, d, self.n) + np.bincount(j, d, self.n)
        offset = 3 * sum(np.dot(b, v) for b, v in zip(self.b, dual)) - B.sum()
        x, cost = cut(i, j, unary, self.perim + 0.5 * (A + B), self.lockA, self.lockB)
        return offset + cost

    def hard(self, mask, theta):
        # Only the graph prior to smoothing. Disconnected components without ports are harmless.
        mask = mask.ravel()
        if not mask[self.lockA].all() or mask[self.lockB].any():
            return None
        i, j = self.i, self.j
        cost = self.perim[mask[i] != mask[j]].sum()
        for part, b, lam in zip((mask, ~mask), self.b, self.lambdas(theta)):
            lab = label(part.reshape(self.shape))[0].ravel()
            if len(set(lab[b != 0])) != 1 or 0 in lab[b != 0]:
                return None
            take = lab == lab[b != 0][0]
            keep = take[i] & take[j]
            ids = np.cumsum(take) - 1
            cost += (
                lam
                * transport(
                    take.sum(), ids[i[keep]], ids[j[keep]], b[take], self.L[keep], 16
                )[0]
            )
        return float(cost)

    def propose(self, theta=0.5, restart=0, repel=None):
        if not self.possible():
            return [], []
        u = np.full(self.n, 0.5)
        if restart:
            x, y, z = self.xyz.T
            u += 0.18 * np.sin(0.43 * x - 0.52 * y + 0.61 * z)
        u[self.lockA] = self.levels[-1]
        u[self.lockB] = self.levels[0]
        log = []
        seeds = []
        prev = None
        if repel is None:
            repel = np.zeros(self.n)
        plain = [v[2] * lam for v, lam in zip(self.base, self.lambdas(theta))]
        lb = self.bound(theta, plain)
        for step, m in enumerate([2, 2, 2, 3, 3, 4, 4, 4]):
            mass, dual, gap = self.split(theta, m, u)
            if step <= 2:
                # Also optimize a single amplitude of the dual witness.
                for mult in [0.25, 0.5, 1.0]:
                    lb = max(lb, self.bound(theta, [q * mult for q in dual]))

            def value(t):
                return (
                    mass[0] / t**m + mass[1] / (1 - t) ** m + t * repel
                ).sum() + np.dot(self.perim, abs(t[self.i] - t[self.j]))

            old = value(u)
            nxt, labels = self.layers(mass, m, repel)
            new = value(nxt)
            assert new <= old + 1.0e-4
            changes = int((nxt != u).sum())
            log.append(
                dict(
                    step=step,
                    m=m,
                    flow_gap=gap,
                    soft_before=old,
                    soft_after=new,
                    bound=lb,
                    changes=changes,
                    overlap=float(np.mean(4 * nxt * (1 - nxt))),
                )
            )
            u = nxt
            if step in [2, 7]:
                for k, mask in enumerate(labels):
                    seeds.append(
                        (f"{theta:.2f}/{restart}/{m}/{k}", mask.reshape(self.shape))
                    )
        return seeds, log
