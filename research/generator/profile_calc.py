import numpy as np


def station_profile(mask, uv, axis, D, axial):
    # Central derivatives in lattice units, odd ghost across mid-link no-slip walls.
    xyz = np.array(np.where(mask))
    u = uv[:, :3].astype(float)
    field = np.zeros(tuple(np.array(mask.shape) + 2) + (3,))
    field[tuple(xyz + 1)] = u
    valid = np.pad(mask, 1)
    deriv = []
    for q in range(3):
        d = np.eye(3, dtype=int)[:, q, None]

        def sample(delta):
            idx = tuple(xyz + 1 + delta)
            return np.where(valid[idx][:, None], field[idx], -u)

        deriv.append((sample(d) - sample(-d)) * 0.5)
    G = np.stack(deriv, axis=2)
    e = 0.5 * np.square(G + G.transpose(0, 2, 1)).sum((1, 2))
    bands = np.bincount(np.floor(axial).astype(int), weights=e, minlength=14)
    assert len(bands) == 14 and bands.sum() > 0
    return (bands / bands.sum()).tolist()
