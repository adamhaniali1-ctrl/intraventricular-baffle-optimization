"""Whole-MRI software check. Does not emit anatomical results for untrained weights."""

import argparse, torch, nibabel as nib, numpy as np, json
from network import VSD


def read(path):
    obj = nib.as_closest_canonical(nib.load(path))
    if (
        len(obj.shape) != 3
        or min(obj.shape) < 16
        or obj.header.get_xyzt_units()[0] != "mm"
    ):
        raise ValueError("Use a single 3D NIfTI in mm")
    A = np.array(obj.affine, dtype=np.float32)
    if not np.isfinite(A).all() or abs(np.linalg.det(A[:3, :3])) < 1e-7:
        raise ValueError("Invalid affine")
    v = np.asarray(obj.dataobj, dtype=np.float32)
    if not np.isfinite(v).all():
        raise ValueError("Nonfinite scan")
    lo, hi = np.percentile(v, [0.2, 99.8])
    if hi - lo < 1e-6:
        raise ValueError("Flat intensity range")
    v = np.clip(v, lo, hi).astype("f")
    v = (v - v.mean()) / max(v.std(), 1.0e-6)
    return torch.from_numpy(np.ascontiguousarray(v))[None, None], torch.from_numpy(A)


@torch.no_grad()
def check(path):
    torch.manual_seed(983)
    v, a = read(path)
    m = VSD().eval()
    out = m(v, a)
    assert all(torch.isfinite(t).all() for t in out.values())
    return dict(
        weights="random",
        purpose="input and tensor checks only",
        candidate_shape=list(out["loop"].shape),
        finite=True,
        status="untrained_review",
        released_rim=None,
    )


if __name__ == "__main__":
    torch.set_num_threads(2)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("scan")
    a = p.parse_args()
    print(json.dumps(check(a.scan)))
