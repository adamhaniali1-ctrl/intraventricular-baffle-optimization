from rim6 import *
from flatten import unfold
from collections import Counter


def layout_audit(k, j):
    # Separate kinematic stress. Carry the identical sheet over the raw wall
    # at the same x,y and height above support. Do not flatten a second time.
    v, t = wall(field(k))
    f, loop, z = lift(v, t, plans(k)[j])
    v[:, 2] += z
    met, uv, _ = unfold(v, f, loop)
    raw = wall(field(np.load("tiles/" + k + ".npz")["raw"]))[0]
    raw[:, 2] += z

    def calc(surf):
        a, b, c = surf[f].transpose(1, 0, 2)
        u = b - a
        w = c - a
        L = np.linalg.norm(u, axis=1)
        x = (u * w).sum(1) / L
        y = np.linalg.norm(np.cross(u, w), axis=1) / L
        r, s, t = uv[f].transpose(1, 0, 2)
        P = (s - r) / L[:, None]
        Q = (t - r - x[:, None] * P) / y[:, None]
        sv = np.linalg.svd(np.stack([P, Q], axis=-1), compute_uv=False)
        nxt = np.roll(loop, -1)
        stretch = np.linalg.norm(uv[loop] - uv[nxt], axis=1) / np.linalg.norm(
            surf[loop] - surf[nxt], axis=1
        )
        return (
            np.max(sv[:, 0] / sv[:, 1]),
            max(sv.max(), 1 / sv.min()) - 1,
            max(abs(stretch - 1)),
        )

    assert np.allclose(
        calc(v), [met[t] for t in ["Kmax", "strain_proxy", "seam_distortion"]]
    )
    levels = {}
    for pc in (10, 25, 50, 75, 100):
        K, S, E = calc(v + (raw - v) * (pc / 100))
        levels["pass_" + str(pc)] = bool(K <= 1.08 and S <= 0.35 and E <= 0.25)

    return dict(
        **levels,
        raw_K=K,
        raw_scale=S,
        raw_edge=E,
        template_ok=bool(K <= 1.08 and S <= 0.35 and E <= 0.25),
    )


def choose(a, metric):
    return min(a, key=lambda r: (r[metric], r["B"], r["id"]))["id"] if a else ""


def mark(a, m):
    for r in a:
        r[m] = not any(
            s["B"] <= r["B"]
            and s["worst"] <= r["worst"]
            and (s["B"] < r["B"] or s["worst"] < r["worst"])
            for s in a
        )


def results():
    allrows = []
    pairs = []
    summary = []
    fine = []
    sc = list(csv.DictReader(open("screen.csv")))
    rot = list(csv.DictReader(open("rotations.csv")))
    for k in studies:
        prior = old(k)
        cap = min(float(r["other"]) for r in prior if r["id"][0] == "B")
        group = []
        for rec in sc:
            if rec["key"] != k or rec["prior"] == rec["extra"] == "False":
                continue
            j = rec["id"]
            base = next((r for r in prior if r["id"] == j), None)
            b = json.load(open(f"fluid/{k}-{j}-B.json")) if not base else None
            if b is not None and not b["passed"]:
                raise ValueError("invalid B")
            B = float(base["other"]) if base else b["core"]
            d = json.load(open(f"fluid/{k}-{j}-4.json"))
            if [r["index"] for r in d] != list(range(23)):
                raise ValueError("incomplete fluid audit")
            for r in d:
                pairs.append(
                    {
                        h: r.get(h)
                        for h in "key id index status passed D margin buffer pressure speed flux_err mach steps discard lost port_cells".split()
                    }
                )
            ok = [r for r in d if r["passed"]]
            worst = max(ok, key=lambda r: r["pressure"]) if len(ok) == 23 else None
            layout = layout_audit(k, j)
            angles = sum(
                r["buffered"] == "23" for r in rot if r["key"] == k and r["id"] == j
            )
            group.append(
                dict(
                    key=k,
                    id=j,
                    extra=not bool(base),
                    B=B,
                    cap=cap,
                    under_cap=B <= cap,
                    ok=len(ok),
                    orientations=angles,
                    primary=d[0]["pressure"] if d[0]["passed"] else None,
                    worst=worst["pressure"] if worst else None,
                    adverse=worst["index"] if worst else None,
                    rim_front=False,
                    frozen_overlap_mm=float(rec["max_overlap_mm"]),
                    seam_mm=float(rec["peak_seam_mm"]),
                    **layout,
                )
            )
            f = Path(f"fluid/{k}-{j}-6.json")
            if f.exists():
                fq = json.load(open(f))
                assert len(fq) == 23
                fine.append(
                    dict(
                        key=k,
                        id=j,
                        passed=sum(a["passed"] for a in fq),
                        primary=fq[0]["pressure"],
                        worst=(
                            max(a["pressure"] for a in fq)
                            if all(a["passed"] for a in fq)
                            else None
                        ),
                    )
                )
        assert len(group) == len(prior) + sum(
            r["key"] == k and r["extra"] == "True" for r in sc
        )
        valid = [r for r in group if r["ok"] == 23]
        mark(valid, "rim_front")
        limited = [r for r in valid if r["under_cap"]]
        initial = [r for r in group if r["under_cap"] and r["primary"] is not None]
        both = [r for r in limited if r["template_ok"]]
        summary.append(
            dict(
                key=k,
                screened=sum(a["key"] == k for a in sc),
                all_outlines=sum(a["key"] == k and a["count"] == "23" for a in sc),
                simulated=len(group),
                passed=len(valid),
                front=sum(r["rim_front"] for r in valid),
                primary=choose(initial, "primary"),
                rim_only=choose(limited, "worst"),
                raw_pattern=sum(r["template_ok"] for r in group),
                combined=choose(both, "worst"),
                frozen_exact=sum(
                    r["seam_mm"] < 1e-8
                    and r["frozen_overlap_mm"] == 0
                    and r["ok"] == 23
                    for r in group
                ),
            )
        )
        allrows += group
    for name, data0 in [
        ("ranked", allrows),
        ("pairs", pairs),
        ("summary", summary),
        ("fine", fine),
    ]:
        if data0:
            csvwrite(name + ".csv", data0)
    print(*summary, sep="\n")
    print(Counter(r["status"] for r in pairs))
    print(fine)


if __name__ == "__main__":
    results()
