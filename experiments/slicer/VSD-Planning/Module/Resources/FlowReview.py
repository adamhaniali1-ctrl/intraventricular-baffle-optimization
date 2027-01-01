"""Section-wise, steady viscous approximation on a variable passage.
Coordinates in mm. No clinical prediction or 3D CFD is performed.
"""

import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk

MU = 0.0035
PA_PER_MMHG = 133.322387415
RANKS = ("Weighted", "Lowest loss", "Least volume", "Mask fit", "Peak speed")
PALETTE = [
    (0.11, 0.32, 0.73),
    (0.08, 0.74, 0.85),
    (0.52, 0.87, 0.63),
    (1.0, 0.79, 0.27),
    (0.97, 0.30, 0.14),
]


def conductance(low, high, width):
    """Ritz approximation to -laplacian(u)=1 with zero boundary velocity.
    Trial functions (y-floor)(roof-y) times continuous piecewise linear
    functions across the width. Integrate exactly on each linear strip
    using analytic y moments and three-point Gauss in x. Return mm^4.
    """
    h = high - low
    if np.any(width <= 0) or np.any(h[..., 1:-1] <= 0) or np.any(h[..., [0, -1]] != 0):
        raise ValueError("Invalid section outline")
    dx = width[..., None] / (h.shape[-1] - 1)
    a = np.diff(low, axis=-1) / dx
    b = np.diff(high, axis=-1) / dx
    energy = (1 + a * a - a * b + b * b) / 3
    rhs = np.zeros_like(h, dtype=float)
    diag = np.zeros_like(rhs)
    off = np.zeros_like(a)
    for q, w in zip(
        (0.5 - np.sqrt(0.15), 0.5, 0.5 + np.sqrt(0.15)), (5 / 18, 4 / 9, 5 / 18)
    ):
        p = 1 - q
        H = p * h[..., :-1] + q * h[..., 1:]
        load = w * dx * H**3 / 6
        mass = 6 * energy * load
        mix = w * H**4 * (b - a) / 12
        stiff = w * H**5 / (30 * dx)
        rhs[..., :-1] += p * load
        rhs[..., 1:] += q * load
        diag[..., :-1] += p * p * mass - 2 * p * mix + stiff
        diag[..., 1:] += q * q * mass + 2 * q * mix + stiff
        off += p * q * mass + (p - q) * mix - stiff
    x = rhs.copy()
    for i in range(1, h.shape[-1]):
        t = off[..., i - 1] / diag[..., i - 1]
        x[..., i] -= t * x[..., i - 1]
        diag[..., i] -= t * off[..., i - 1]
    if np.any(diag <= 0):
        raise ValueError("Singular section")
    x[..., -1] /= diag[..., -1]
    for i in reversed(range(h.shape[-1] - 1)):
        x[..., i] = (x[..., i] - off[..., i] * x[..., i + 1]) / diag[..., i]
    k = np.sum(x * rhs, axis=-1)
    if not np.all(np.isfinite(k) & (k > 0)):
        raise ValueError("Section solve failed")
    return k


def pareto(loss, volume):
    weak = (loss[:, None] <= loss) & (volume[:, None] <= volume)
    strict = (loss[:, None] < loss) | (volume[:, None] < volume)
    return ~(weak & strict).any(0)


def normalize(x):
    return (x - x.min()) / max(float(np.ptp(x)), 1e-15)


class Analysis:
    def __init__(self, g, rate=15):
        self.g = g
        floor = (g.floor - g.start) @ g.up
        roof = (g.skin - g.start) @ g.up
        self.K = conductance(floor, roof, g.width)
        self.ds = np.linalg.norm(np.diff(g.rail, axis=1), axis=2)
        self.distance = np.cumsum(np.pad(self.ds, ((0, 0), (1, 0))), axis=1)
        resistance = MU * 1000 / PA_PER_MMHG / self.K
        segment = 0.5 * (resistance[:, 1:] + resistance[:, :-1]) * self.ds
        self.unitP = np.pad(
            np.cumsum(segment[:, ::-1], axis=1)[:, ::-1], ((0, 0), (0, 1))
        )
        self.ml = g.volume / 1000
        self.setRate(rate)
        self.rank()

    def setRate(self, rate):
        if not 2 <= rate <= 40:
            raise ValueError("Inflow must be 2 to 40 mL/s")
        self.rate = float(rate)
        self.speed = self.rate / self.g.lumenArea
        self.pressure = self.rate * self.unitP
        self.loss = self.pressure[:, 0]
        self.peak = self.speed.max(1)

    def rank(self, weight=50, mode=0, strict=False, frontOnly=False):
        if not 0 <= weight <= 100:
            raise ValueError("Loss weight out of range")
        self.weight = weight
        self.mode = mode
        self.strict = strict
        self.frontOnly = frontOnly
        g = self.g
        ids = g.unique
        if strict:
            ids = ids[g.bad[ids] == 0]
        self.eligible = ids
        self.front = np.zeros(len(g.skin), bool)
        self.score = np.full(len(g.skin), np.nan)
        if len(ids):
            self.front[ids] = pareto(self.loss[ids], self.ml[ids])
            self.score[ids] = (
                weight * normalize(self.unitP[ids, 0])
                + (100 - weight) * normalize(self.ml[ids])
            ) / 100
        if frontOnly:
            ids = ids[self.front[ids]]
        criterion = (self.score, self.loss, self.ml, g.bad, self.peak)[mode]
        self.order = ids[
            np.lexsort((ids, self.ml[ids], self.loss[ids], g.bad[ids], criterion[ids]))
        ]
        self.place = {int(j): i + 1 for i, j in enumerate(self.order)}
        return self.order


class Map:
    """One reusable scalar display and one moving station in the MRML scene."""

    def __init__(self, bv, boundary, tube):
        self.tube = tube
        self.bv = bv
        self.boundary = boundary
        self.color = None
        self.cache = None

    def draw(self, model, j, field, index):
        g = model.g
        if g is not self.bv.g or g.key != self.bv.work.key:
            raise ValueError("Stale study")
        v = (model.speed, model.pressure)[field]
        name = ("Mean speed (m/s)", "Viscous pressure (mmHg)")[field]
        hi = float(v[[g.a, g.b]].max())
        key = (id(model), g.key, g.source, j, field, model.rate, hi)
        if key != self.cache:
            if self.color is None or not self.color.GetScene():
                self.color = self.bv.scene.AddNewNodeByClass(
                    "vtkMRMLProceduralColorNode", "Baffle review / scale"
                )
            lut = self.color.GetColorTransferFunction()
            lut.RemoveAllPoints()
            for level, rgb in zip(np.linspace(0, hi, len(PALETTE)), PALETTE):
                lut.AddRGBPoint(float(level), *rgb)
            self.color.Modified()
            mesh = self.bv.base.surface(self.boundary.vertices(g, j), g.faces)
            m = g.skin.shape[2]
            data = numpy_to_vtk(
                np.r_[np.repeat(v[j], m), np.repeat(v[j], m - 2)], deep=True
            )
            data.SetName(name)
            mesh.GetPointData().SetScalars(data)
            self.cache = key
            self.mesh = mesh
        node = self.bv.update("Section estimates", self.mesh, (1, 1, 1))
        node.SetAttribute(self.bv.base.TAG + "Candidate", str(j + 1))
        d = node.GetDisplayNode()
        d.SetAndObserveColorNodeID(self.color.GetID())
        d.SetActiveScalarName(name)
        d.SetScalarRangeFlag(d.UseManualScalarRange)
        d.SetScalarRange(0.0, hi)
        d.SetScalarVisibility(True)
        d.SetAmbient(0.55)
        d.SetDiffuse(0.5)
        d.SetOpacity(1.0)
        d.SetVisibility2D(True)
        d.SetSliceIntersectionThickness(3)
        for i, label, rgb in [
            (0, "VSD end", (0.04, 0.85, 1.0)),
            (-1, "Aortic end", (1.0, 0.31, 0.18)),
        ]:
            self.bv.update(
                label, self.tube(self.boundary.loop(g, j, i), 0.011 * g.length), rgb
            )
        self.mark(model, j, index)
        return hi

    def mark(self, model, j, index):
        g = model.g
        self.bv.update(
            "Sample section",
            self.tube(self.boundary.loop(g, j, index), 0.009 * g.length),
            (1, 1, 1),
        )
