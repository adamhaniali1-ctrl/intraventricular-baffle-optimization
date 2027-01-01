import json, numpy as np, ctypes as c, time, os
from pathlib import Path
from scipy.ndimage import label
from search import field, keys
from surface import wall, lift, sample, certify, covers

directions = np.array(
    [
        [1, 0, 0],
        [0, 1, 0],
        [0, 0, 1],
        [1, 1, 0],
        [1, -1, 0],
        [1, 0, 1],
        [1, 0, -1],
        [0, 1, 1],
        [0, 1, -1],
    ]
)
from geometry import cases


def patch(key, j):
    v, t = wall(field(key))
    plan = cases(key)[j]
    f, r, z = lift(v, t, plan)
    certify(v, f, r, z)
    return v, t, z, plan


def domain(key, j, D, side, shift=0, phase=0.5):
    v, t, z, d = patch(key, j)
    x, y = (np.indices((14 * D,) * 2) + 0.5) / D
    b = sample(v[:, 2], x, y)
    top = b + sample(z, x, y)
    low, high = (b, top) if side == "A" else (top, b + 6)
    a = (
        np.arange(np.floor(low.min() * D) - 1, np.ceil(high.max() * D) + 1) + phase
    ) / D
    mask = (a >= low[:, :, None]) & (a < high[:, :, None])
    lab, _ = label(mask)
    count = np.bincount(lab.ravel())[1:]
    mask = lab == (count.argmax() + 1)
    i, k, l = np.nonzero(mask)
    X = x[i, k]
    Y = y[i, k]
    Z = a[l]
    if side == "A":
        base = mask.argmax(axis=-1)[i, k] == l

        def port(x0, y0):
            p = base & (abs(X - x0) < 1.5) & (abs(Y - y0) < 1.5)
            assert p.sum() == (3 * D) ** 2
            return p

        inlet = port(3, 7 + shift)
        outlet = port(11, 7)
        axial = X
        section = (X >= 5) & (X < 9)
    else:
        inlet = k == 0
        outlet = k == 14 * D - 1
        axial = Y
        section = (Y >= 3) & (Y < 11)
    return (
        mask,
        inlet,
        outlet,
        axial,
        section,
        np.c_[X, Y, Z],
        1 - count.max() / count.sum(),
    )


def simulate(
    mask,
    inlet,
    outlet,
    axis,
    axial,
    mid,
    D,
    Re=12,
    U=0.02,
    limit=15000,
    tol=0.0003,
    area=9,
):
    n = mask.sum()
    ids = np.full(np.add(mask.shape, 2), -1, np.int32)
    ids[1:-1, 1:-1, 1:-1][mask] = np.arange(n)
    off = np.r_[
        np.zeros((1, 3), int), np.stack((directions, -directions), 1).reshape(-1, 3)
    ]
    stride = np.array(ids.strides) // 4
    neighbors = ids.ravel()[np.flatnonzero(ids.ravel() >= 0)[:, None] - off @ stride]
    rev = np.r_[0, np.arange(1, 19).reshape(-1, 2)[:, ::-1].ravel()]
    links = np.ascontiguousarray(
        np.where(
            neighbors >= 0,
            19 * neighbors + np.arange(19),
            19 * np.arange(n)[:, None] + rev,
        ),
        np.int32,
    )
    Q = U * area * D * D
    source = np.ascontiguousarray(
        Q * (inlet / inlet.sum() - outlet / outlet.sum()), np.float32
    )
    uv = np.empty((n, 4), np.float32)
    info = np.zeros(3)
    nu = U * D * 3 / Re
    solver = c.CDLL(str(Path("flow.so").resolve())).solve
    ptr = lambda a: c.c_void_p(a.ctypes.data)
    tick = time.monotonic()
    steps = solver(
        int(n),
        ptr(links),
        ptr(source),
        c.c_float(nu),
        limit,
        127,
        c.c_double(tol),
        ptr(uv),
        ptr(info),
    )
    elapsed = time.monotonic() - tick
    if not np.isfinite(uv).all() or not np.isfinite(info).all():
        raise ValueError("solver diverged")
    speed = np.linalg.norm(uv[:, :3], axis=1)
    pressure = uv[:, 3].astype(float)
    dp = (pressure[inlet].mean() - pressure[outlet].mean()) / U**2
    # Net axial flux across sample planes in the central segment (cell momentum).
    plane = np.rint(axial * D - 0.5).astype(int)
    flux = np.bincount(plane, weights=uv[:, axis])[np.unique(plane[mid])] / Q

    # Fixed sections bracket the central region, separated from port forcing.
    # Midpoint of the two neighboring cell averages interpolates to the target plane.
    def section(x):
        sl = abs(axial - x) < 0.51 / D
        return pressure[sl].mean() / U**2

    x0, x1 = (5.0, 9.0) if axis == 0 else (2.0, 12.0)
    core = section(x0) - section(x1)
    # Additional exploratory pressure probes for the A channel only.
    bulk = {}
    if axis == 0:
        # Central 2 x 2 projected window above each distributed port.
        # Remove forcing cells and sample the middle third of the local gap.
        lateral = (np.nonzero(mask)[1] + 0.5) / D
        level = np.cumsum(mask, axis=2)[mask] - 0.5
        frac = level / mask.sum(2)[np.nonzero(mask)[:2]]

        def probe(x):
            sl = (
                (abs(axial - x) < 1)
                & (abs(lateral - 7) < 1)
                & (frac > 1 / 3)
                & (frac < 2 / 3)
                & ~inlet
                & ~outlet
            )
            return pressure[sl].mean() / U**2

        bulk = {"extended": probe(3) - probe(11)}
    metrics = dict(
        **bulk,
        core=core,
        n=int(n),
        steps=steps,
        seconds=round(elapsed, 3),
        nu=nu,
        errU=info[0],
        errP=info[1],
        drift=info[2],
        pressure=dp,
        speed=np.percentile(speed[mid], 95) / U,
        peak=speed[mid].max() / U,
        mach=speed.max() * np.sqrt(3),
        flux_err=max(abs(flux - 1))
    )
    return metrics, uv


def case(key, j, D, side, Re=12, U=0.02, shift=0, phase=0.5, **opts):
    m, i, o, a, mid, pos, discard = domain(key, j, D, side, shift, phase)
    d, uv = simulate(m, i, o, int(side == "B"), a, mid, D, Re, U, **opts)
    return dict(
        key=key,
        j=j,
        D=D,
        side=side,
        Re=Re,
        U=U,
        shift=shift,
        phase=phase,
        discard=discard,
        **d
    )
