from routes65 import *
from sim import simulate, label
from scipy.ndimage import label


def domains(a, b, z, d, beta, D, side, phase=0.5):
    x, y = (np.indices((14 * D,) * 2) + 0.5) / D
    q = a[:, 2] + beta * (b[:, 2] - a[:, 2])
    low = sample(a[:, 2] - z + beta * d, x, y, 8)
    high = sample(q, x, y, 8)
    if side == "B":
        low, high = high, low + 6
    axis = (
        np.arange(np.floor(low.min() * D) - 1, np.ceil(high.max() * D) + 1) + phase
    ) / D
    mask = (axis >= low[:, :, None]) & (axis < high[:, :, None])
    lab, _ = label(mask)
    cnt = np.bincount(lab.ravel())[1:]
    mask = lab == cnt.argmax() + 1
    i, j, h = np.nonzero(mask)
    floor = h == mask.argmax(-1)[i, j]
    return mask, x, y, i, j, floor, float(1 - cnt.max() / cnt.sum())


def solve65(job):
    k, n, src, taper, amp, beta, D, side, scenario, tag = job
    a, b, f, r, z, d = design(k, n, src, 8, amp, taper)
    q = mapped(k)
    P = railset(k)[n]
    if min(margin(P, s) for s in q) <= 0:
        raise ValueError("rim check failed")
    mask, x, y, i, j, floor, discard = domains(a, b, z, d, beta, D, side)
    out = []
    for ix in scenario:
        info = dict(
            key=k,
            rail=n,
            source=src,
            taper=taper,
            amp=amp,
            wall=beta,
            D=D,
            side=side,
            index=ix,
            discard=discard,
            passed=False,
            tag=tag,
        )
        out.append(info)
        if side == "A":
            port = inside(x, y, q[ix])
            target = (abs(x - 11) < 1.5) & (abs(y - 7) < 1.5)
            inlet = port[i, j] & floor
            outlet = target[i, j] & floor
            if (
                inlet.sum() != port.sum()
                or outlet.sum() != target.sum()
                or min(inlet.sum(), outlet.sum()) < 4
                or (inlet & outlet).any()
            ):
                info["reason"] = "lost port cells"
                continue
            axial = x[i, j]
            mid = (axial > max(5.0, axial[inlet].max() + 0.75)) & (axial < 9)
        else:
            inlet = j == 0
            outlet = j == 14 * D - 1
            axial = y[i, j]
            mid = (axial >= 3) & (axial < 11)
        res, _ = simulate(
            mask, inlet, outlet, int(side == "B"), axial, mid, D, limit=22000
        )
        ok = (
            res["steps"] > 0
            and res["flux_err"] < 0.001
            and res["mach"] < 0.15
            and discard < 0.01
            and res["pressure"] > 0
        )
        info.update(
            **res, passed=bool(ok), value=res["pressure" if side == "A" else "core"]
        )
    print(
        tag,
        k,
        n,
        taper,
        amp,
        beta,
        D,
        side,
        sum(r["passed"] for r in out),
        round(out[0].get("value", 0), 4),
        flush=True,
    )
    return out


def run65(jobs, name):
    with ProcessPoolExecutor(4) as ex:
        res = sum(ex.map(solve65, jobs), [])
    Path(name + ".json").write_text(json.dumps(res, default=float, allow_nan=False))


if __name__ == "__main__":
    jobs = [
        (k, 0, sources[k], 2.5 if k == "000" else 1, amp, beta, D, side, [0], "scan")
        for k in ["000", "025", "035"]
        for amp in (1.0, 0.9, 0.85)
        for beta in (0, 1)
        for D, side in [(3, "B"), (4, "A")]
    ]
    run65(jobs, "scan65")
