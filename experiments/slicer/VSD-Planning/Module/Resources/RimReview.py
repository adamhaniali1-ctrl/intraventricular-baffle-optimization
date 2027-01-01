"""Rim inspection in world (RAS) millimetres, independent of the Slicer widget."""

from pathlib import Path
import json
import numpy as np
import vtk


def unit(v):
    a = np.linalg.norm(v)
    if a < 1e-7:
        raise ValueError("Degenerate review axis")
    return v / a


def measure(p):
    centered = p - p.mean(0)
    u, v = np.linalg.svd(centered, full_matrices=False)[2][:2]
    x, y = centered @ u, centered @ v
    area = abs(x @ np.roll(y, -1) - y @ np.roll(x, -1)) / 2
    length = np.linalg.norm(p - np.roll(p, 1, axis=0), axis=1).sum()
    span = np.linalg.norm(p[:, None] - p, axis=2).max()
    return np.array([area, length, span])


def frame(points, rvDir):
    center = points.mean(0)
    normal = np.linalg.svd(points - center, full_matrices=False)[2][2]
    if normal @ rvDir < 0:
        normal = -normal
    up = np.eye(3)[2] if abs(normal[2]) < 0.92 else np.eye(3)[1]
    horizontal = unit(np.cross(up, normal))
    return center, horizontal, np.cross(normal, horizontal), normal


def sphere(point, r):
    s = vtk.vtkSphereSource()
    s.SetCenter(*point)
    s.SetRadius(r)
    s.SetThetaResolution(28)
    s.SetPhiResolution(20)
    s.Update()
    return s.GetOutput()


class RimReview:
    def __init__(self, workspace, base):
        self.work = workspace
        self.base = base
        self.root = workspace.root.parent
        self.digests = json.loads((self.root / "FullMRI/sources.json").read_text())
        self.scene = workspace.scene
        self.nodes = {}
        self.runs = {}
        self.style = "RimNet"
        self.index = 0
        self.side = "Face"
        self.spread = False

    def node(self, role):
        for n in range(self.scene.GetNumberOfNodesByClass("vtkMRMLModelNode")):
            obj = self.scene.GetNthNodeByClass(n, "vtkMRMLModelNode")
            if obj.GetAttribute(self.base.TAG + "Review") == role:
                return obj
        return None

    def hide(self):
        for k in ("MRI rim", "Shape spread", "Edge sample"):
            n = self.node(k)
            if n and n.GetDisplayNode():
                n.GetDisplayNode().SetVisibility(False)

    def setModel(self, role, poly, color, opacity=1.0, onSlices=True):
        n = self.node(role)
        if n is None:
            n = self.scene.AddNewNodeByClass("vtkMRMLModelNode", "VSD review / " + role)
            n.SetAttribute(self.base.TAG + "Review", role)
        n.SetAttribute(self.base.TAG + "Study", self.work.key)
        n.SetAndObservePolyData(poly)
        n.CreateDefaultDisplayNodes()
        d = n.GetDisplayNode()
        d.SetVisibility(False)
        d.SetVisibility2D(onSlices)
        d.SetVisibility3D(True)
        d.SetColor(*color)
        d.SetAmbient(0.5)
        d.SetDiffuse(0.62)
        d.SetSpecular(0.13)
        d.SetOpacity(opacity)
        d.SetBackfaceCulling(False)
        d.SetSliceIntersectionThickness(2)
        self.nodes[role] = n

    def validate(self, key, d):
        if (
            d.get("case") != key
            or d.get("source_sha256") != self.digests[key]
            or d.get("clinical_use") is not False
        ):
            raise ValueError("MRI identity or research status mismatch")
        if d["status"] == "review" and d.get("loop_ras_mm") is None:
            return
        if d["status"] != "candidate":
            raise ValueError("Unexpected model result")
        info = self.work.index[key]
        points = np.asarray(d["loop_ras_mm"], float)
        if points.shape != (64, 3) or not np.isfinite(points).all():
            raise ValueError("Invalid model rim")
        ijk = (points - info["origin"]) / info["spacing"]
        if ijk.min() < -0.5 or (ijk - np.array(info["shape"])).max() > -0.5:
            raise ValueError("Rim outside displayed MRI")
        ch = d["conditional_shape"]
        bounds = np.array(ch["radius_p05_p95_mm"])
        if (
            bounds.shape != (64, 2)
            or not np.isfinite(bounds).all()
            or np.any(bounds[:, 0] > bounds[:, 1])
        ):
            raise ValueError("Invalid conditional range")

    def load(self, result=None):
        self.hide()
        key = self.work.key
        if result is None:
            result = self.runs.get(key) or json.loads(
                (self.root / "Prediction" / (key + ".json")).read_text()
            )
        self.validate(key, result)
        self.result = result
        self.available = result["status"] == "candidate"
        self.style = "RimNet" if self.available else "Contact"
        self.index = 0
        self.spread = False
        self.side = "Face"
        with np.load(self.work.root / (key + ".npz")) as data:
            self.contact = data["ring"].copy()
        self.metrics = {"Contact": measure(self.contact)}
        if self.available:
            self.loop = np.asarray(result["loop_ras_mm"])
            self.metrics["RimNet"] = measure(self.loop)
            self.radius = np.clip(self.metrics["RimNet"][2] * 0.021, 0.22, 0.68)
            self.setModel(
                "MRI rim", self.base.makeRim(self.loop, self.radius), (0.08, 0.92, 1.0)
            )
            ch = result["conditional_shape"]
            self.ranges = np.array(ch["radius_p05_p95_mm"])
            origin = np.array(ch["center_ras_mm"])
            direction = np.asarray(ch["direction_vectors"])
            band = origin + direction[:, None, :] * self.ranges[:, :, None]
            triangles = []
            for i in range(0, 128, 2):
                j = (i + 2) % 128
                triangles.extend([(i, j, i + 1), (i + 1, j, j + 1)])
            self.setModel(
                "Shape spread",
                self.base.surface(band.reshape(-1, 3), triangles),
                (0.15, 0.79, 1.0),
                0.35,
                False,
            )
        self.updateFrame()

    def updateFrame(self):
        self.points = self.contact if self.style == "Contact" else self.loop
        info = self.work.index[self.work.key]
        # The arrow convention points toward the bulk of the RV label.
        rv = np.array(self.work.sources[self.base.NAMES[1]].GetCenter())
        lv = np.array(self.work.sources[self.base.NAMES[0]].GetCenter())
        self.center, self.x, self.y, self.z = frame(self.points, rv - lv)
        self.extent = max(
            16.0,
            self.metrics["Contact" if self.style == "Contact" else "RimNet"][2] * 1.64,
        )
        if self.style == "Compare":
            self.extent = max(
                self.extent,
                2.45 * np.linalg.norm(self.contact - self.center, axis=1).max(),
            )
        if self.style == "Contact":
            self.radius = np.clip(self.metrics["Contact"][2] * 0.021, 0.22, 0.68)
        else:
            self.radius = np.clip(self.metrics["RimNet"][2] * 0.021, 0.22, 0.68)
        self.index %= len(self.points)
        self.updateMarker()

    def updateMarker(self):
        self.point = self.points[self.index]
        self.setModel(
            "Edge sample", sphere(self.point, 2.05 * self.radius), (1.0, 0.72, 0.12)
        )
        self.nodes["Edge sample"].GetDisplayNode().SetVisibility(self.side == "Edge")

    def display(self):
        if self.available:
            self.nodes["MRI rim"].GetDisplayNode().SetVisibility(
                self.style != "Contact"
            )
            self.nodes["Shape spread"].GetDisplayNode().SetVisibility(
                self.style != "Contact" and self.spread
            )
        self.nodes["Edge sample"].GetDisplayNode().SetVisibility(self.side == "Edge")
        d = self.work.nodes["rim"].GetDisplayNode()
        d.SetVisibility(self.style != "RimNet")
        d.SetVisibility3D(self.style != "RimNet")
        d.SetVisibility2D(self.style != "RimNet")

    def planes(self):
        # Red shows the best-fit plane. Green crosses the rim radially.
        # Yellow is tangential and passes through the gold point during edge review.
        offset = self.point - self.center
        radial = unit(offset - self.z * (offset @ self.z))
        tangent = unit(np.cross(self.z, radial))
        position = self.point if self.side == "Edge" else self.center
        for tag, center, x, y in [
            ("Red", self.center, self.x, self.y),
            ("Green", position, radial, self.z),
            ("Yellow", position, tangent, self.z),
        ]:
            sn = self.scene.GetSingletonNode(tag, "vtkMRMLSliceNode")
            if not sn:
                continue
            matrix = sn.GetSliceToRAS()
            for j, vec in enumerate([x, y, np.cross(x, y), center]):
                for i in range(3):
                    matrix.SetElement(i, j, float(vec[i]))
            w, h, _ = sn.GetDimensions()
            ratio = max(1, w) / max(1, h)
            size = self.extent * (
                0.72 if tag != "Red" and self.side == "Edge" else 1.05
            )
            sn.SetFieldOfView(
                size * max(1, ratio), size * max(1, 1 / ratio), sn.GetFieldOfView()[2]
            )
            sn.UpdateMatrices()

    def aim(self, view, camera, ratio):
        direction = -self.z if self.side == "Reverse" else self.z
        scale = 0.54 * self.extent * max(1.0, 1 / max(0.1, ratio))
        view.SetFieldOfView(scale)
        camera.SetFocalPoint(*self.center)
        camera.SetPosition(
            *(self.center + direction * 4 * self.work.index[self.work.key]["scale"])
        )
        camera.SetViewUp(*self.y)
        camera.ParallelProjectionOn()
        camera.SetParallelScale(scale)
        camera.OrthogonalizeViewUp()
