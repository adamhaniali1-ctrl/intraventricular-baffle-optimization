"""Choose local strips directly. Integer master, independent minimum-cut checks.
All geometry uses artificial grid units. Only valid on the toy chamber family.
"""

from prototype import *
from sheet import sample, lower_bound
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csr_matrix


def build(
    kind,
    offsets=(0, -1, 1),
    target=60,
    limit=90,
    warm=True,
    threshold=None,
    flip=False,
    local=True,
    extend=True,
    expand=True,
    pathfilter=False,
    chart=None,
    avoid=(),
    wide=False,
    room=False,
):
    start = time.perf_counter()
    roof, block = chamber(kind)
    mask = (np.arange(Z) < roof[..., None]).ravel()
    needed = np.zeros_like(block)
    for d in offsets:
        for ends in ports(d):
            needed.ravel()[ends // Z] = True
    needed = binary_dilation(needed)
    # Every strip covers a central column. Support is always on z=0.
    # [lo,hi] is a closed integer interval inclusive of both endpoints.
    lib = []
    groups = []
    coords = []
    products = 1
    for i in range(X):
        group = []
        choices = (
            [(4, 10, 0)]
            if i in (0, X - 1)
            else itertools.product(range(3, 7), range(8, 12), range(1, 4))
        )
        for l, r, h in choices:
            if chart is not None and i in (1, 13) and (l, r) != (4, 10):
                continue
            # Require full coverage of [1.5,4.5] x [3.5,10.5].
            # Ends x=1 and x=5 may touch the y limits, but x=2..4 must strictly enclose them.
            if (
                wide
                and 1 <= i <= 5
                and (l > 4 or r < 10 or (2 <= i <= 4 and (l > 3 or r < 11)))
            ):
                continue
            H = sample(l, r, h)
            if h and (
                block[i, l : r + 1].any()
                or np.any(needed[i] & ((np.arange(Y) < l) | (np.arange(Y) > r)))
            ):
                continue
            if (
                (H >= roof[i]).any()
                or (H[block[i]] > 0).any()
                or (H[needed[i]] == 0).any()
            ):
                continue
            group.append(len(lib))
            lib.append(H)
            coords.append([i, l, r, h])
        if not group:
            return dict(status="empty strip set", station=i)
        products *= len(group)
        groups.append(np.array(group))
    lib = np.array(lib)
    coords = np.array(coords)
    if pathfilter and threshold is not None:
        from path_filter import prune

        good = prune(coords, groups, threshold, flip, chart)
        if good is None:
            return dict(status="infeasible", failed=0)
        lib, coords = lib[good], coords[good]
        groups = [np.flatnonzero(coords[:, 0] == i) for i in range(X)]
    m = len(coords)
    owner = coords[:, 0]
    # Matrix mapping strip selections to the A label of each voxel.
    entries = (np.arange(Z) < lib[..., None]).reshape(m, -1)
    row, col = np.nonzero(entries)
    M = csr_matrix((np.ones(len(row)), (row, owner[row] * Y * Z + col)), shape=(m, N))
    rows = []
    lb = []
    ub = []

    def add(coef, low, high):
        rows.append(coef)
        lb.append(low)
        ub.append(high)

    for g in groups:
        a = np.zeros(m + 1)
        a[g] = 1
        add(a, 1, 1)
    for g, j in zip(groups[1:-2], groups[2:-1]):
        for k in (1, 2, 3):
            a = np.zeros(m + 1)
            a[g] = coords[g, k]
            a[j] = -coords[j, k]
            add(a, -1, 1)

    for prev in avoid:
        # Require at least 4 different interior profiles (synthetic diversity test).
        matches = np.all(coords[:, 1:] == np.asarray(prev)[owner], axis=1)
        add(np.r_[matches, 0.0], -np.inf, X - 4)
    if warm:
        # Each A path crosses each x station in 4..10.
        # Each P path crosses each y plane. The number of available
        # cells in one such layer bounds paths over its exit faces.
        for k in range(4, 11):
            add(np.r_[-target * lib.sum(1) * (owner == k), 1], -np.inf, 0)
        for k in range(Y - 1):
            # Exact number of P links crossing a y-plane for each strip choice.
            cols = np.maximum(
                0,
                np.minimum(roof[owner, k], roof[owner, k + 1])
                - np.maximum(lib[:, k], lib[:, k + 1]),
            )
            add(np.r_[-9 * cols, 1], -np.inf, 0)
    # Maximize a whole-number numerator over 9*target. Break ties by
    # minimizing A-side cell count. No cell volume is a medical target.
    cost = np.r_[lib.sum(1), -(N + 1.0)]
    if room:
        # Keep the original primary score. Among tied candidates maximize
        # summed A-side cross section at stations 5..9, then compactness.
        cost = np.r_[
            lib.sum(1) * (1.0 - (N + 1) * ((owner >= 5) & (owner <= 9))),
            -float((N + 1) ** 2),
        ]
    checks = [(ports(o), target) for o in offsets] + [(pulmonary(mask), 9)]
    history = []
    bad = 0
    learned = set()
    lower = Bounds(np.zeros(m + 1), np.r_[np.ones(m), 9 * target])
    for step in range(limit):
        ans = milp(
            cost,
            integrality=np.ones(m + 1),
            bounds=lower,
            constraints=LinearConstraint(csr_matrix(np.array(rows)), lb, ub),
            options={"mip_rel_gap": 0.0, "time_limit": 15.0},
        )
        if ans.status == 2:
            return dict(status="infeasible", failed=bad)
        if not ans.success:
            return dict(status="unresolved", reason=ans.message)
        sol = ans.x.round().astype(int)
        bound = int(sol[-1])
        H = lib[sol[:-1] == 1]
        assert screen(H[None], roof, block, offsets).size == 1
        A = (np.arange(Z) < H[..., None]).ravel()
        assert np.array_equal(np.asarray(M.T @ sol[:-1]).ravel(), A)
        seq = np.flatnonzero(sol[:-1])
        strips = coords[seq, 1:]
        triples = np.stack([strips[:-2], strips[1:-1], strips[2:]], 1)
        k = lower_bound(triples, flip, chart, np.arange(1, 14))
        # Tighten x-planes with variable overlap of two neighboring arches.
        for i in range(4, 10):
            if target * np.minimum(H[i], H[i + 1]).sum() >= bound:
                continue
            for side in (0, 1):
                left = H[i] < H[i + 1] if side == 0 else H[i] <= H[i + 1]
                coeff = lib[:, left].sum(1) * (owner == i) + lib[:, ~left].sum(1) * (
                    owner == i + 1
                )
                add(np.r_[-target * coeff, 1], -np.inf, 0)
        if threshold is not None and k.max() > threshold + 1e-8:
            if not local:
                a = np.r_[sol[:-1], 0]
                add(a, -np.inf, len(seq) - 1)
                bad += 1
                continue
            for i0 in np.where(k > threshold + 1e-8)[0]:
                if not expand:
                    a = np.zeros(m + 1)
                    a[seq[i0 : i0 + 3]] = 1
                    add(a, -np.inf, 2)
                    continue
                # Failures depend only on three adjacent strip choices.
                # Hold two choices fixed and exclude every failing third option.
                current = seq[i0 : i0 + 3]
                for q in range(3):
                    fixed = tuple(np.delete(current, q))
                    key = (int(i0), int(q), fixed)
                    if key in learned:
                        continue
                    learned.add(key)
                    opts = groups[i0 + q]
                    all3 = np.repeat(triples[i0][None], len(opts), axis=0)
                    all3[:, q] = coords[opts, 1:]
                    forbidden = opts[
                        lower_bound(all3, flip, chart, i0 + 1) > threshold + 1e-8
                    ]
                    assert current[q] in forbidden
                    vec = np.zeros(m + 1)
                    vec[list(fixed)] = 1
                    vec[forbidden] = 1
                    add(vec, -np.inf, 2)
            bad += 1
            continue
        vals = []
        nc = 0
        for j, (ends, scale) in enumerate(checks):
            primary = j < len(offsets)
            label = A if primary else mask & ~A
            v, cuts = evaluate(label, ends, True)
            vals.append(int(v))
            if v * scale >= bound:
                continue
            for i1, i2, c0 in cuts[: (2 if extend else 1)]:
                keep = mask[i1] & mask[i2]
                i1, i2 = i1[keep], i2[keep]
                # min(b_u,b_v) <= b_u AND <= b_v. Select the currently
                # smaller endpoint for a linear upper bound tight here.
                for reverse in (False, True):
                    ids = np.where(
                        label[i1] < label[i2] if reverse else label[i1] <= label[i2],
                        i1,
                        i2,
                    )
                    coeff = M @ np.bincount(ids, minlength=N)
                    const = c0
                    if not primary:
                        coeff = -coeff
                        const += len(ids)
                    assert int(np.sum(sol[:-1] * coeff)) + const == v
                    add(np.r_[-scale * coeff, 1], -np.inf, scale * const)
                    nc += 1
        score = min(q * u for q, (_, u) in zip(vals, checks))
        history.append(
            dict(
                upper=bound,
                score=score,
                caps=vals,
                cuts=nc,
                grid=H.tolist(),
                strips=strips.tolist(),
                K=max(k),
            )
        )
        if not nc:
            assert score == bound
            return dict(
                status="solved",
                failed=bad,
                learned=len(learned),
                strip_count=m,
                cartesian=str(products),
                area=int(surface(H[None])[0]),
                score=score,
                volume=int(H.sum()),
                seconds=round(time.perf_counter() - start, 4),
                history=history,
            )
    return dict(
        status="unresolved", reason="iteration limit", failed=bad, history=history
    )
