"""Deterministic, image-constrained surface exploration. No clinical decision logic."""

import math, importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "VSDBoundary", str(Path(__file__).with_name("Boundary.py"))
)
boundary = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(boundary)
import numpy as np

FAMILIES = ("Direct", "Side A", "Side B", "Early bend", "Late bend", "S-bend")
SORTS = (
    "Mask fit",
    "Shortest path",
    "Least material",
    "Widest middle",
    "Most different from A",
)
STRIPS = 49
COLUMNS = 25


def unit(v):
    size = np.linalg.norm(v)
    if size < 1e-8:
        raise ValueError("Cannot resolve axes for this study")
    return v / size


def faces(rows=STRIPS, cols=COLUMNS):
    a = (np.arange(rows - 1)[:, None] * cols + np.arange(cols - 1)).ravel()
    return (a[:, None] + [0, cols, cols + 1, 0, cols + 1, 1]).reshape(-1, 3)


def contactPoints(labels, origin, step, end):
    # Determine scale from the RV/aorta shared voxel faces near the stored junction.
    points = []
    for i in range(3):
        a, b = np.swapaxes(labels, 0, i)[:-1], np.swapaxes(labels, 0, i)[1:]
        q = np.argwhere(((a == 2) & (b == 5)) | ((a == 5) & (b == 2))).astype(float)
        q[:, 0] += 0.5
        q[:, [0, i]] = q[:, [i, 0]]
        points.extend(origin + q * step)
    if len(points) < 3:
        raise ValueError("Aortic junction unavailable")
    p = np.array(points)
    if np.linalg.norm(p.mean(0) - end) > max(step):
        raise ValueError("Inconsistent aortic junction")
    return p


def openingScale(p, filled=False):
    axes = np.linalg.svd(p - p.mean(0), compute_uv=False)[:2] / np.sqrt(len(p))
    return np.sqrt(axes.prod()) * (4 if filled else np.sqrt(8))


def meanDistance(p, q):
    return np.linalg.norm(p - q, axis=-1).mean(axis=(-1, -2))


class Search:
    def __init__(self, info, labels, rim, source, poly):
        self.source = source
        self.key = info["key"]
        self.step = np.array(info["spacing"])
        self.origin = np.array(info["origin"])
        self.labels = labels
        self.rim = np.asarray(rim, float)
        self.start = self.rim.mean(0) if source == "RimNet" else np.array(info["start"])
        self.end = np.array(info["end"])
        self.axis = unit(self.end - self.start)
        self.length = np.linalg.norm(self.end - self.start)
        self.mid = (self.start + self.end) * 0.5
        rv = np.argwhere(labels == 2) * self.step + self.origin - self.mid
        near = rv[
            (abs(np.einsum("ij,j->i", rv, self.axis)) < self.length * 0.2)
            & (np.linalg.norm(rv, axis=1) < self.length * 0.61)
        ]
        if len(near) < 8:
            raise ValueError("Insufficient RV label near route")
        vec = near.mean(0)
        self.up = unit(vec - self.axis * (np.dot(vec, self.axis)))
        self.side = unit(np.cross(self.up, self.axis))
        self.inSize = openingScale(self.rim)
        self.outSize = openingScale(
            contactPoints(labels, self.origin, self.step, self.end), True
        )
        self.tri = faces()
        boundary.choose_axes(self)
        self.generate(poly)

    def outside(self, p):
        ijk = np.floor((p - self.origin) / self.step + 0.5).astype(np.int32)
        valid = np.all((ijk >= 0) & (ijk < self.labels.shape), axis=-1)
        return ~valid | (
            self.labels[
                tuple(
                    np.moveaxis(np.clip(ijk, 0, np.array(self.labels.shape) - 1), -1, 0)
                )
            ]
            != 2
        )

    def profile(self, t):
        # Shared end dimensions, independently varied midspan and taper.
        h = np.sin(np.pi * t)
        span = 0.62 * ((1 - t) * self.inSize + t * self.outSize)
        width = span * (
            1 + h * (self.w[:, None] + self.taper[:, None] * np.cos(np.pi * t))
        )
        height = span * (
            0.48 + h * (self.h[:, None] - 0.5 * self.taper[:, None] * np.cos(np.pi * t))
        )
        return width, height

    def arch(self, t, rail, u):
        w, h = self.profile(t)
        return (
            rail[..., None, :]
            + (w[..., None] * u * 0.5)[..., None] * self.side
            + (h[..., None] * (0.55 - u**2))[..., None] * self.up
        )

    def dp(self, target):
        # A path chooses one of 49 transverse positions at each of seven stations.
        # The path pays for out-of-mask cross-section samples, travel and deviation.
        t = np.arange(1, 8) / 8
        uv = np.stack(np.meshgrid(np.arange(-3, 4), np.arange(-3, 4)), axis=-1).reshape(
            -1, 2
        )
        offsets = (uv[:, 0, None] * self.side + uv[:, 1, None] * self.up) * (
            0.105 * self.length
        )
        shift = offsets / self.length
        dist = np.sum((shift[:, None] - shift[None]) ** 2, axis=-1)
        travel = 0.11 * (np.sqrt(1 + 64 * dist) - 1)
        cost = travel[24][None, :]
        parent = []
        w, h = self.profile(t)
        u = np.linspace(-1, 1, 9)
        for j, f in enumerate(t):
            center = self.start + f * (self.end - self.start) + offsets
            # All six families share the same 48 section profiles.
            section = (
                w[:48, j, None, None] * 0.5 * u[:, None] * self.side
                + h[:48, j, None, None] * (0.55 - u[:, None] ** 2) * self.up
            )
            section = np.concatenate(
                (
                    section,
                    section[:, [0]]
                    + (section[:, [-1]] - section[:, [0]])
                    * np.linspace(0.15, 0.85, 5)[None, :, None],
                ),
                axis=1,
            )
            bad = self.outside(center[None, :, None, :] + section[:, None]).mean(2)
            bias = ((shift[None] - target[:, None, j + 1] / self.length) ** 2).sum(2)
            if j:
                c = cost[:, :, None] + travel
                parent.append(np.argmin(c, axis=1))
                cost = c.min(1)
            cost = cost + np.tile(bad, (6, 1)) * 2.4 + 3.4 * bias
        ids = [(cost + travel[24]).argmin(1)]
        for prev in reversed(parent):
            ids.append(prev[np.arange(len(cost)), ids[-1]])
        result = np.zeros_like(target)
        result[:, 1:8] = offsets[np.stack(ids[::-1], axis=1)]
        return result

    def evaluate(self, control):
        t = self.t
        offsets = np.einsum("ij,bjk->bik", self.basis, control)
        rail = self.start + t[:, None] * (self.end - self.start) + offsets
        skin = self.arch(t, rail, np.linspace(-1, 1, COLUMNS))
        # Interior 80% only. Exclude end transitions at the two label boundaries.
        cut = skin[:, 5:-5]
        base = (
            cut[:, :, [0]]
            + (cut[:, :, [-1]] - cut[:, :, [0]])
            * np.linspace(0.1, 0.9, 9)[None, None, :, None]
        )
        samples = np.concatenate((cut, base, rail[:, 5:-5, None]), axis=2)
        bad = self.outside(samples)
        length = np.linalg.norm(np.diff(rail, axis=1), axis=-1).sum(1)
        return bad.sum((1, 2)), length, rail, skin, bad

    def generate(self, poly):
        params = np.stack(
            np.meshgrid(
                np.arange(6),
                [-0.22, 0.02, 0.26, 0.5],
                [-0.19, 0.015, 0.22, 0.425],
                [-0.32, 0, 0.32],
                indexing="ij",
            ),
            -1,
        ).reshape(-1, 4)
        self.family = params[:, 0].astype(int)
        self.w, self.h, self.taper = params[:, 1:].T
        t = np.linspace(0, 1, 9)
        bow = np.sin(np.pi * t)
        skew = np.cos(np.pi * t)
        lateral = np.array(
            [
                0 * bow,
                -0.32 * bow,
                0.32 * bow,
                -0.19 * bow * (1 + skew),
                0.19 * bow * (1 - skew),
                0.32 * np.sin(2 * np.pi * t),
            ]
        )
        lift = np.array(
            [
                0 * bow,
                0.10 * bow,
                0.10 * bow,
                0.29 * bow * (1 + skew),
                0.29 * bow * (1 - skew),
                0.17 * bow,
            ]
        )
        target = self.length * (
            lateral[self.family, :, None] * self.side
            + lift[self.family, :, None] * self.up
        )
        target[:, [0, -1]] = 0
        self.t = np.linspace(0, 1, STRIPS)
        self.basis = np.stack(
            [math.comb(8, i) * self.t**i * (1 - self.t) ** (8 - i) for i in range(9)],
            axis=1,
        )
        # Keep the preferred route when already clear. Otherwise take a less
        # divergent solution if it is as good as the complete correction.
        guided = self.dp(target)
        bad, length, rail, skin, flags = self.evaluate(target)
        self.initial = bad.copy()
        for a in (0.5, 1.0):
            trial = self.evaluate((1 - a) * target + a * guided)
            use = trial[0] < bad
            for x, y in zip((bad, length, rail, skin, flags), trial):
                x[use] = y[use]
        self.rail = rail
        self.skin = skin.astype(np.float32)
        self.flags = flags
        self.count = flags.shape[1] * flags.shape[2]
        self.bad = bad
        self.path = length
        self.width, self.height = self.profile(self.t)
        boundary.constrain(self, poly)
        self.area = np.zeros(len(bad))
        for sl in np.array_split(np.arange(len(bad)), 12):
            a, b, c = (
                self.skin[sl].reshape(len(sl), -1, 3)[:, self.tri].transpose(2, 0, 1, 3)
            )
            self.area[sl] = np.linalg.norm(np.cross(b - a, c - a), axis=2).sum(1) / 2
        # Each curve advances monotonically in the common longitudinal direction.
        self.unique = np.sort(
            np.unique(
                self.skin[:, ::6, ::6].round(4).reshape(len(bad), -1),
                axis=0,
                return_index=True,
            )[1]
        )
        self.a = int(self.order()[0])
        self.b = self.contrast(self.a)
        self.sorted = self.order()

    def distance(self, a):
        return meanDistance(self.skin, self.skin[a])

    def contrast(self, a):
        # Compare against a different shape in the best 20% for mask fit.
        idx = self.order()
        cutoff = self.bad[idx[len(idx) // 5]]
        pool = idx[(self.bad[idx] <= cutoff) & (idx != a)]
        dist = self.distance(a)
        return int(pool[dist[pool].argmax()])

    def order(self, mode=0, group=-1, a=None):
        ids = self.unique
        if group >= 0:
            ids = ids[self.family[ids] == group]
        primary = (
            [self.bad, self.path, self.area, -self.width[:, STRIPS // 2]][mode]
            if mode < 4
            else -self.distance(a)
        )
        return ids[
            np.lexsort(
                (
                    ids,
                    self.area[ids],
                    self.path[ids],
                    self.ambiguous.sum((1, 2))[ids],
                    self.jumpCount[ids],
                    self.bad[ids],
                    primary[ids],
                )
            )
        ]

    def conflicts(self, j):
        return boundary.cloud(self, j)[self.flags[j]]


def tube(points, radius):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk

    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points, dtype="f"), deep=True))
    line = vtk.vtkCellArray()
    line.InsertNextCell(len(points))
    for i in range(len(points)):
        line.InsertCellPoint(i)
    data = vtk.vtkPolyData()
    data.SetPoints(pts)
    data.SetLines(line)
    t = vtk.vtkTubeFilter()
    t.SetInputData(data)
    t.SetNumberOfSides(12)
    t.SetRadius(radius)
    t.CappingOn()
    t.Update()
    return t.GetOutput()


def dots(points, radius):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk

    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points, dtype="f"), deep=True))
    data = vtk.vtkPolyData()
    data.SetPoints(pts)
    ball = vtk.vtkSphereSource()
    ball.SetRadius(radius)
    ball.SetPhiResolution(8)
    ball.SetThetaResolution(10)
    glyph = vtk.vtkGlyph3D()
    glyph.SetSourceConnection(ball.GetOutputPort())
    glyph.SetInputData(data)
    glyph.ScalingOff()
    glyph.Update()
    return glyph.GetOutput()


class BaffleView:
    # Reuse the two existing display models. All additional overlays are scoped
    # to the active comparison so browsing never appends a model per candidate.
    def __init__(self, work, base):
        self.work = work
        self.base = base
        self.scene = work.scene
        self.tag = base.TAG + "BaffleOverlay"
        self.g = None
        self.rendered = None
        self.pos = STRIPS // 2
        self.focus = True
        self.isolate = False
        self.markBad = False
        self.layer = "Joined"
        self.seamOn = True
        self.station = False

    def overlays(self):
        for j in range(self.scene.GetNumberOfNodesByClass("vtkMRMLModelNode")):
            n = self.scene.GetNthNodeByClass(j, "vtkMRMLModelNode")
            if n.GetAttribute(self.tag):
                yield n

    def hide(self):
        for n in self.overlays():
            d = n.GetDisplayNode()
            if d:
                d.SetVisibility(False)

    def update(self, role, mesh, color, visible=True):
        n = next((n for n in self.overlays() if n.GetAttribute(self.tag) == role), None)
        if not n:
            n = self.scene.AddNewNodeByClass(
                "vtkMRMLModelNode", "Baffle review / " + role
            )
            n.SetAttribute(self.tag, role)
        n.SetAttribute(self.base.TAG + "Study", self.g.key)
        if mesh is not None:
            n.SetAndObservePolyData(mesh)
        if not n.GetDisplayNode():
            n.CreateDefaultDisplayNodes()
        d = n.GetDisplayNode()
        d.SetVisibility2D(False)
        d.SetVisibility3D(True)
        d.SetColor(*color)
        d.SetAmbient(0.42)
        d.SetDiffuse(0.66)
        d.SetBackfaceCulling(False)
        d.SetVisibility(bool(visible and mesh is not None))
        return n

    def load(self, source, rim):
        with np.load(self.work.root / (self.work.key + ".npz")) as z:
            g = Search(
                self.work.index[self.work.key],
                z["labels"],
                rim,
                source,
                self.work.sources[self.base.NAMES[1]],
            )
        self.hide()
        self.g = g
        self.rendered = None
        self.pos = STRIPS // 2
        self.station = False
        self.isolate = False
        self.markBad = False
        self.layer = "Joined"
        self.seamOn = True

    def draw(self, mode, showRim=True):
        g = self.g
        if g is None or g.key != self.work.key:
            raise ValueError("Generate candidates for the current study.")
        key = (
            g.a,
            g.b,
            mode,
            self.markBad,
            self.layer,
            self.seamOn,
            id(self.work.nodes["A"]),
            id(self.work.nodes["B"]),
        )
        refresh = self.rendered != key
        if refresh:
            self.hide()
        for slot, j, col in (
            ("A", g.a, (1.0, 0.75, 0.25)),
            ("B", g.b, (0.19, 0.94, 0.77)),
        ):
            n = self.work.nodes[slot]
            active = slot in mode
            show2d = bool(n.GetDisplayNode().GetVisibility2D())
            if refresh:
                n.SetAndObservePolyData(
                    self.base.surface(g.skin[j].reshape(-1, 3), g.tri)
                )
                n.SetName(
                    "HV %s / %s %s #%03d / %s"
                    % (g.key, slot, g.source, j + 1, FAMILIES[g.family[j]])
                )
                n.SetAttribute(self.base.TAG + "Candidate", str(j + 1))
                n.SetAttribute(self.base.TAG + "Anchor", g.source)
            d = n.GetDisplayNode()
            d.SetColor(*col)
            d.SetOpacity(0.7 if mode == "AB" else 1.0)
            d.SetVisibility(active and self.layer in ("Joined", "Patch"))
            if not active:
                continue
            if self.layer in ("Joined", "Support", "Passage"):
                unified = self.layer == "Passage"
                role = slot + (" passage" if unified else " RV boundary estimate")
                mesh = None
                if refresh:
                    mesh = (
                        self.base.surface(boundary.vertices(g, j), g.faces)
                        if unified
                        else self.base.surface(
                            g.floor[j].reshape(-1, 3), g.tri[:, ::-1]
                        )
                    )
                    layer = self.update(
                        role,
                        mesh,
                        (
                            ((0.35, 0.71, 1.0) if slot == "A" else (0.32, 0.97, 0.88))
                            if unified
                            else (0.79, 0.38, 0.32)
                        ),
                    )
                    layer.SetAttribute(self.base.TAG + "Candidate", str(j + 1))
                    layer.SetAttribute(self.base.TAG + "Anchor", g.source)
                else:
                    layer = next(
                        x for x in self.overlays() if x.GetAttribute(self.tag) == role
                    )
                d = layer.GetDisplayNode()
                d.SetOpacity(0.60 if mode == "AB" else (0.70 if unified else 1.0))
                d.SetVisibility2D(show2d)
                d.SetSliceIntersectionThickness(3)
            if refresh:
                if self.seamOn:
                    for k in (0, 1):
                        self.update(
                            slot + " edge " + str(k + 1),
                            tube(g.seams[j, :, k], 0.009 * g.length),
                            (0.99, 0.92, 0.75),
                        )
                if self.layer in ("Joined", "Passage"):
                    for i, name, color in (
                        (0, "inlet", (0.04, 0.85, 1.0)),
                        (-1, "outlet", (1.0, 0.31, 0.18)),
                    ):
                        self.update(
                            slot + " " + name,
                            tube(boundary.loop(g, j, i), 0.012 * g.length),
                            color,
                        )
                if self.layer == "Passage":
                    center = 0.5 * (
                        g.skin[j, :, COLUMNS // 2] + g.floor[j, :, COLUMNS // 2]
                    )
                    self.update(
                        slot + " section centers",
                        tube(center, 0.009 * g.length),
                        (0.92, 0.98, 1.0),
                    )
                if self.markBad:
                    outside = g.conflicts(j)
                    caution = np.vstack(
                        [
                            g.seams[j][g.ambiguous[j]],
                            ((g.seams[j, 1:] + g.seams[j, :-1]) * 0.5)[g.jumps[j]],
                        ]
                    )
                    for label, pts, color in (
                        (" outside RV", outside, (1.0, 0.025, 0.08)),
                        (" uncertain edge", caution, (1.0, 0.50, 0.04)),
                    ):
                        if len(pts):
                            self.update(
                                slot + label, dots(pts, 0.014 * g.length), color
                            )
        self.rendered = key
        if g.source == "RimNet":
            r = self.base.makeRim(g.rim, 0.008 * g.length)
            d = self.update("MRI start", r, (1.0, 0.34, 0.82), showRim).GetDisplayNode()
            d.SetVisibility2D(bool(showRim))
        if self.isolate:
            for name in self.base.NAMES + ["cut"]:
                self.work.nodes[name].GetDisplayNode().SetVisibility(False)
            self.work.nodes["rim"].GetDisplayNode().SetVisibility3D(False)
            for n in self.overlays():
                if n.GetAttribute(self.tag) == "MRI start":
                    n.GetDisplayNode().SetVisibility3D(False)
        self.drawStation(mode)

    def drawStation(self, mode):
        g = self.g
        for slot, j in (("A", g.a), ("B", g.b)):
            line = boundary.loop(g, j, self.pos)
            if self.layer == "Patch":
                line = g.skin[j, self.pos]
            if self.layer == "Support":
                line = g.floor[j, self.pos]
            self.update(
                slot + " station",
                tube(line, g.length * 0.012) if self.station else None,
                (1.0, 1.0, 1.0),
                self.station and slot in mode,
            )

    def planes(self):
        g = self.g
        for tag, x, y, c in [
            ("Red", g.side, g.up, g.start + g.axis * g.length * g.t[self.pos]),
            ("Green", g.side, g.axis, g.mid),
            ("Yellow", g.up, g.axis, g.mid),
        ]:
            sn = self.scene.GetSingletonNode(tag, "vtkMRMLSliceNode")
            if not sn:
                continue
            mat = sn.GetSliceToRAS()
            for j, v in enumerate((x, y, np.cross(x, y), c)):
                for i in range(3):
                    mat.SetElement(i, j, float(v[i]))
            w, h, _ = sn.GetDimensions()
            r = max(1, w) / max(1, h)
            size = max(g.length * 1.5, self.g.inSize * 1.3)
            sn.SetFieldOfView(
                size * max(1, r), size * max(1, 1 / r), sn.GetFieldOfView()[2]
            )
            sn.UpdateMatrices()

    def aim(self, view, camera, ratio):
        g = self.g
        direction = unit(0.88 * g.side + 0.28 * g.up - 0.70 * g.axis)
        up = unit(g.axis - direction * (direction @ g.axis))
        scale = max(0.76 * g.length, 0.68 * g.inSize, 0.72 * g.outSize) * max(
            1.0, 1 / max(0.1, ratio)
        )
        view.SetFieldOfView(scale)
        camera.SetFocalPoint(*g.mid)
        camera.SetPosition(*(g.mid + direction * 4 * self.work.index[g.key]["scale"]))
        camera.SetViewUp(*up)
        camera.ParallelProjectionOn()
        camera.SetParallelScale(scale)
        camera.OrthogonalizeViewUp()
