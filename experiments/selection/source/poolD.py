from simulate_pool import *
from enumerate_pool import distances
from compare import descriptors


def choose(k):
    old = [a for a in rows("S1_targets") if a["study"] == k]
    g = [
        a
        for a in rows(k + "-screen")
        if a["pattern"] == "True"
        and a["rail"] + "/" + a["source"] not in {o["design"] for o in old}
    ]
    extra = [
        z for z in rows("new") + rows("freshB") + rows("freshC") if z["study"] == k
    ]
    g = [
        a
        for a in g
        if a["rail"] + "/" + a["source"] not in {o["design"] for o in extra}
    ]
    archived = [
        descriptors(k, int(a["rail"]), a["source"], float(a["amplitude"]))[1]
        for a in extra
    ]
    archived += [
        descriptors(k, int(a["rail"]), a["source"], float(a["amplitude"]))[1]
        for a in rows(k + "-extra")
    ]
    archived += [
        descriptors(k, config(k)[0], a["source"], float(a["amplitude"]))[1]
        for a in rows("accepted65")
        if a["key"] == k and a["screen"] == "True"
    ]
    assert len(archived) == 136
    zp = []
    can = []
    # Read candidate geometry only. Begin with most B room, then farthest from picks.
    for r in g:
        n = int(r["rail"])
        j = r["source"]
        amp = float(r["amplitude"])
        p, z = descriptors(k, n, j, amp)
        zp.append(z)
        can.append(
            dict(
                study=k,
                design=str(n) + "/" + j,
                rail=n,
                source=j,
                amplitude=amp,
                taper=r["taper"],
                proxy_A=p[0],
                min_area_B=-p[1],
            )
        )
    D = distances(np.stack(archived + zp))[136:]
    keep = D[:, :136].min(1) > 1.0e-6
    distance = D[:, 136:]
    available = np.flatnonzero(keep)
    idx = [max(available, key=lambda i: can[i]["min_area_B"])]
    while len(idx) < 24:
        v = distance[:, idx].min(1)
        p = available[np.argmax(v[available])]
        assert v[p] > 1.0e-6
        idx.append(p)
    ans = [dict(can[i], nearest_old=float(D[i, :136].min())) for i in idx]
    print(
        k, len(available), min(a["nearest_old"] for a in ans), float(v[p]), flush=True
    )
    return ans


def simulate_new(chosen):
    Path("runs").mkdir(exist_ok=True)
    jobs = [
        (
            a["study"],
            int(a["rail"]),
            a["source"],
            float(a["taper"]),
            float(a["amplitude"]),
            0,
            D,
            s,
            [0],
            "fresh",
        )
        for a in chosen
        for D, s in [(4, "A"), (3, "B")]
    ]
    with ProcessPoolExecutor(4) as ex:
        list(ex.map(run, jobs))


if __name__ == "__main__":
    if not Path("freshD.csv").exists():
        chosen = sum([choose(k) for k in ("000", "025", "035")], [])
        csvwrite("freshD.csv", chosen)
    simulate_new(rows("freshD"))
