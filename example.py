"""Compare two synthetic patches on one fixed surface. No scan files required."""

from pathlib import Path
import numpy as np
from research.generator.base.surface import wall, lift, certify, covers, sample


def build():
    vertices, triangles = wall(lambda x, y: 0.025 * (x - 7) ** 2 + 0.012 * (y - 7) ** 2)
    patches = []
    for height in (1.5, 2.8):
        shape = np.tile([5, 9, height], (15, 1))
        shape[[0, -1], 2] = 0
        faces, seam, z = lift(vertices, triangles, shape)
        certify(vertices, faces, seam, z)
        assert covers(vertices, z, 0)
        patches.append((faces, seam, z))
    assert np.array_equal(patches[0][1], patches[1][1])
    return vertices, patches


def render(vertices, patches, destination):
    import matplotlib.pyplot as plt

    fig, (a, b) = plt.subplots(
        1,
        2,
        figsize=(9.5, 3.6),
        layout="constrained",
        gridspec_kw={"width_ratios": [1.2, 1]},
    )
    colors = ("#166881", "#ab4b2a")
    y = np.linspace(3, 11, 401)
    x = np.full_like(y, 7.0)
    base = sample(vertices[:, 2], x, y)
    a.plot(y, base, color="#303b49", lw=1.6, label="Fixed wall")
    a.fill_between(y, -0.25, base, color="#e4e8ed")
    for i, (f, seam, z) in enumerate(patches):
        a.plot(y, base + sample(z, x, y), lw=2, color=colors[i], label=f"Patch {i+1}")
        print(
            f"Patch {i+1}: {len(f)} triangles, {len(seam)} seam vertices, maximum lift {z.max():.3f}"
        )
    a.set(xlabel="Transverse position", ylabel="Height", ylim=(-0.25, 3.25))
    a.legend(frameon=False, fontsize=9)
    a.set_title("Cross section at x = 7", loc="left", pad=12)
    xy = vertices[patches[0][1], :2]
    b.fill(*xy.T, facecolor="#e0edf0", edgecolor=colors[0], lw=1.6)
    for x in (3, 11):
        b.add_patch(plt.Rectangle((x - 1.5, 5.5), 3, 3, color="#166881"))
        b.text(x, 7, "Port", color="white", ha="center", va="center", fontsize=9)
    b.set(
        xlim=(-0.25, 14.25),
        ylim=(1, 13),
        xlabel="Longitudinal position",
        ylabel="Transverse position",
        aspect="equal",
    )
    b.set_title("Shared footprint", loc="left", pad=12)
    for ax in (a, b):
        ax.spines[["right", "top"]].set_visible(False)
        ax.tick_params(labelsize=9)
    fig.savefig(destination, dpi=165, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O for mesh checks.")
    render(*build(), Path(__file__).with_name("synthetic.png"))
