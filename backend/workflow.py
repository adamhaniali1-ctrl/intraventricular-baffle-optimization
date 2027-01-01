"""Stage 2. Persist only review decisions and accepted edits, never transient UI state."""

from typing import Protocol

DEFAULT = dict(
    p=0,
    mask=[True] * 3,
    opacity=55,
    review=False,
    verified=False,
    layout="Both",
    wall=100,
    mark=True,
    sel="047",
    comp="132",
    saved=[],
    only=False,
    tab=0,
    limit=100,
    gen=300,
    budget=30,
    move=True,
    variation=True,
    flow=True,
    shift=0,
    bow=0,
    sketched=False,
    link=True,
    edit=[0] * 5,
)

# Synthetic fixtures, in display order. Never populated from a scan.
ROWS = {
    "045": [29.3, 8.9, 66.2, 318, 101, 2.6, 96],
    "046": [28.7, 9, 65.4, 316, 114, 2.4, 108],
    "047": [28.4, 9.2, 64.1, 312, 118, 2.1, 111],
    "048": [27.3, 8.5, 63.3, 298, 127, 2.9, 119],
    "049": [29.5, 9.4, 67.2, 321, 113, 2.2, 99],
    "050": [30.1, 9.8, 71.8, 345, 92, 2, 85],
    "132": [28.2, 10.1, 69.8, 354, 83, 1.8, 76],
    "Ref": [29, 8.3, 70, 360, 109, 3.6, 100],
}
GALLERY = list(ROWS)[:6]
LIMITS = dict(
    p=(0, 3, 1),
    tab=(0, 2, 1),
    opacity=(0, 100, 5),
    wall=(10, 100, 5),
    limit=(75, 135, 5),
    gen=(50, 1000, 50),
    budget=(5, 100, 5),
    shift=(-75, 75, 1),
    bow=(-55, 40, 1),
)


def validate(s):
    if not isinstance(s, dict) or s.keys() != DEFAULT.keys():
        raise ValueError("Case fields do not match schema 1.")
    for key, default in DEFAULT.items():
        if type(s[key]) is not type(default):
            raise ValueError("Unexpected field type for " + key)
    for k, (lo, hi, step) in LIMITS.items():
        if not lo <= s[k] <= hi or (s[k] - lo) % step:
            raise ValueError("Check the range for " + k)
    if s["verified"] and not s["review"]:
        raise ValueError("Review the rim before confirming anatomy.")
    if len(s["edit"]) != 5 or any(type(x) is not int or abs(x) > 28 for x in s["edit"]):
        raise ValueError("Invalid guide.")
    if len(s["mask"]) != 3 or any(type(x) is not bool for x in s["mask"]):
        raise ValueError("Invalid layers.")
    if s["layout"] not in ("Both", "Cutaway", "Exterior"):
        raise ValueError("Invalid anatomy layout.")
    if s["sel"] not in ROWS or s["comp"] not in ROWS or s["sel"] == s["comp"]:
        raise ValueError("Choose two distinct examples.")
    if any(n not in GALLERY for n in s["saved"]) or len(set(s["saved"])) != len(
        s["saved"]
    ):
        raise ValueError("Invalid saved designs.")
    if s["p"] == 2 and (
        s["sel"] not in GALLERY
        or (s["only"] and s["saved"] and s["sel"] not in s["saved"])
    ):
        raise ValueError("The selected tunnel is outside this gallery.")
    return s


# An adapter receives an immutable-by-convention snapshot, never a database handle.
# A real implementation must verify artifact revisions before accepting its inputs.
class Adapter(Protocol):
    def run(self, request: dict) -> dict: ...


STEPS = {
    "segmentation": ("VSD-RimNet", ["volume"], ["masks", "rim", "uncertainty"]),
    "anatomy": ("Surface reconstruction", ["masks", "rim"], ["mesh", "landmarks"]),
    "tunnels": ("DPBS", ["mesh", "landmarks", "uncertainty"], ["candidates"]),
    "flow": ("Surrogate + CFD", ["mesh", "candidates"], ["metrics", "flow_fields"]),
}
ADAPTERS: dict[str, Adapter] = {}


def handoff(case):
    s = case["state"]
    params = {
        "segmentation": {},
        "anatomy": {"guide_px": s["edit"], "rim_reviewed": s["review"]},
        "tunnels": {
            "anatomy_reviewed": s["verified"],
            "count": s["gen"],
            "move_attachment": s["move"],
            "vary_rim": s["variation"],
            "minimum_area_mm2": s["limit"],
        },
        "flow": {
            "comparison": [s["sel"], s["comp"]],
            "saved": s["saved"],
            "minimum_area_mm2": s["limit"],
            "budget": s["budget"],
            "vary_rim": s["variation"],
        },
    }
    return {
        "schema": 1,
        "case_id": case["id"],
        "revision": case["revision"],
        "mode": "demo",
        "fixture": "DORV-014",
        "artifacts": {},
        "stages": {
            key: dict(
                method=name,
                requires=needs,
                produces=outputs,
                settings=params[key],
                available=key in ADAPTERS,
            )
            for key, (name, needs, outputs) in STEPS.items()
        },
    }


def run_stage(case, step):
    manifest = handoff(case)
    if step not in STEPS:
        raise ValueError("Unknown module.")
    if manifest["mode"] == "demo" or step not in ADAPTERS:
        raise RuntimeError("Research execution unavailable for this demonstration.")
    spec = manifest["stages"][step]
    if any(key not in manifest["artifacts"] for key in spec["requires"]):
        raise RuntimeError("Required data missing.")
    return ADAPTERS[step].run({**manifest, "step": step})
