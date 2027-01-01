"""Scene operations independent of Qt, used by the module and MRML test."""

from pathlib import Path
import hashlib
import json
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy

TAG = "VSDBafflePlanning."
NAMES = [
    "Left ventricle",
    "Right ventricle",
    "Left atrium",
    "Right atrium",
    "Aorta",
    "Pulmonary artery",
    "Superior vena cava",
    "Inferior vena cava",
]
COLORS = [
    "#d75955",
    "#4891ca",
    "#c66e8f",
    "#7184bf",
    "#de8062",
    "#55b0ad",
    "#6689b1",
    "#6689b1",
]
EXTRA = {
    "cut": ("RV cutaway", COLORS[1]),
    "rim": ("Estimated VSD rim", "#ff56d1"),
    "A": ("Illustrative baffle A", "#ffbc42"),
    "B": ("Illustrative baffle B", "#5debc9"),
}


def surface(points, triangles):
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points, dtype=np.float32), deep=True))
    cells = vtk.vtkCellArray()
    cells.SetData(
        3,
        numpy_to_vtkIdTypeArray(
            np.asarray(triangles, dtype=np.int64).ravel(), deep=True
        ),
    )
    poly = vtk.vtkPolyData()
    poly.SetPoints(pts)
    poly.SetPolys(cells)
    normals = vtk.vtkPolyDataNormals()
    normals.SetInputData(poly)
    normals.SplittingOff()
    normals.ConsistencyOn()
    normals.Update()
    return normals.GetOutput()


def makeRim(points, radius):
    pts = vtk.vtkPoints()
    pts.SetData(numpy_to_vtk(np.ascontiguousarray(points, dtype=np.float32), deep=True))
    lines = vtk.vtkCellArray()
    lines.InsertNextCell(len(points) + 1)
    for i in range(len(points) + 1):
        lines.InsertCellPoint(i % len(points))
    path = vtk.vtkPolyData()
    path.SetPoints(pts)
    path.SetLines(lines)
    tube = vtk.vtkTubeFilter()
    tube.SetInputData(path)
    tube.SetRadius(radius)
    tube.SetNumberOfSides(16)
    tube.Update()
    return tube.GetOutput()


def cutaway(poly, info):
    # Display clipping only. Original surfaces and all image voxels stay unchanged.
    start, end = (np.array(info[k]) for k in ("start", "end"))
    size = np.linalg.norm(end - start)
    sphere = vtk.vtkSphere()
    sphere.SetCenter(*((start + end) / 2 + np.array([0.31, 0.62, 0.14]) * size))
    sphere.SetRadius(1.08 * size)
    clip = vtk.vtkClipPolyData()
    clip.SetInputData(poly)
    clip.SetClipFunction(sphere)
    clip.Update()
    return clip.GetOutput()


def reconstruct(labels, info):
    # A zero border closes vessels even where the scan truncates them.
    img = vtk.vtkImageData()
    img.SetDimensions(*(np.array(labels.shape) + 2))
    img.SetSpacing(*info["spacing"])
    img.SetOrigin(*(np.array(info["origin"]) - info["spacing"]))
    img.GetPointData().SetScalars(
        numpy_to_vtk(np.pad(labels, 1).ravel(order="F"), deep=True)
    )
    for idx in range(1, 9):
        iso = vtk.vtkDiscreteFlyingEdges3D()
        iso.SetInputData(img)
        iso.SetValue(0, idx)
        iso.ComputeScalarsOff()
        iso.ComputeNormalsOff()
        smooth = vtk.vtkWindowedSincPolyDataFilter()
        smooth.SetInputConnection(iso.GetOutputPort())
        smooth.SetNumberOfIterations(18)
        smooth.SetPassBand(0.075)
        smooth.NormalizeCoordinatesOn()
        smooth.NonManifoldSmoothingOn()
        smooth.BoundarySmoothingOff()
        smooth.FeatureEdgeSmoothingOff()
        normals = vtk.vtkPolyDataNormals()
        normals.SetInputConnection(smooth.GetOutputPort())
        normals.ConsistencyOn()
        normals.SplittingOff()
        normals.Update()
        mesh = normals.GetOutput()
        if not mesh.GetNumberOfCells():
            raise ValueError("Missing " + NAMES[idx - 1])
        yield mesh


def reference(node, mri, labels):
    import vtkSegmentationCorePython as core

    node.CreateDefaultDisplayNodes()
    node.GetDisplayNode().SetVisibility(False)
    node.SetReferenceImageGeometryParameterFromVolumeNode(mri)
    rep = (
        core.vtkSegmentationConverter.GetSegmentationBinaryLabelmapRepresentationName()
    )
    shared = core.vtkOrientedImageData()
    mat = vtk.vtkMatrix4x4()
    mri.GetIJKToRASMatrix(mat)
    shared.SetDimensions(*labels.shape)
    shared.SetGeometryFromImageToWorldMatrix(mat)
    shared.GetPointData().SetScalars(numpy_to_vtk(labels.ravel(order="F"), deep=True))
    group = node.GetSegmentation()
    group.SetSourceRepresentationName(rep)
    for i, name in enumerate(NAMES, 1):
        seg = core.vtkSegment()
        seg.SetName(name)
        seg.SetColor(*[v / 255 for v in bytes.fromhex(COLORS[i - 1][1:])])
        seg.SetLabelValue(i)
        seg.AddRepresentation(rep, shared)
        if not group.AddSegment(seg, "HV" + str(i)):
            raise RuntimeError("Could not import " + name)
    d = node.GetDisplayNode()
    d.SetVisibility3D(False)
    d.SetVisibility2DFill(False)
    d.SetVisibility2DOutline(True)
    d.SetOpacity2DOutline(0.94)


def section(poly, axis, level, flip):
    plane = vtk.vtkPlane()
    norm = np.eye(3)[axis]
    plane.SetOrigin(*(level * norm))
    plane.SetNormal(*(norm if flip else -norm))
    clip = vtk.vtkClipPolyData()
    clip.SetInputData(poly)
    clip.SetClipFunction(plane)
    clip.Update()
    return clip.GetOutput()


class Workspace:
    def __init__(self, scene, directory):
        self.scene = scene
        self.root = Path(directory)
        self.index = {
            row["key"]: row
            for row in json.loads((self.root / "index.json").read_text())
        }
        self.nodes = {}
        self.key = None
        self.vr = self.maskKey = self.voxelCase = None
        self.sources = {}
        self.clipKey = (None, None, False)

    def managed(self):
        for cls in (
            "vtkMRMLScalarVolumeNode",
            "vtkMRMLModelNode",
            "vtkMRMLSegmentationNode",
        ):
            for i in range(self.scene.GetNumberOfNodesByClass(cls)):
                n = self.scene.GetNthNodeByClass(i, cls)
                if n.GetAttribute(TAG + "Case") in self.index and n.GetAttribute(
                    TAG + "Role"
                ):
                    yield n

    def valid(self):
        return bool(self.nodes) and all(
            n.GetScene() and n.GetDisplayNode() for n in self.nodes.values()
        )

    def activate(self, key):
        info = self.index[key]
        self.hideVolume()
        if self.nodes and self.valid():
            self.setSection(None, None, False)
        existing = list(self.managed())
        nodes = {
            n.GetAttribute(TAG + "Role"): n
            for n in existing
            if n.GetAttribute(TAG + "Case") == key and n.GetDisplayNode()
        }
        expected = set(["MRI", "Labels", *EXTRA, *NAMES])
        rebuild = any(
            n.GetAttribute(TAG + "Section") == "1"
            or n.GetAttribute(TAG + "Version") != "2"
            for k, n in nodes.items()
            if k in NAMES or k == "cut"
        )
        if rebuild or not expected.issubset(nodes):
            file = self.root / (key + ".npz")
            if hashlib.sha256(file.read_bytes()).hexdigest() != info["sha256"]:
                raise ValueError(
                    "The study file is incomplete. Restore the original Cases folder."
                )
            made = []

            def add(cls, role, title):
                n = self.scene.AddNewNodeByClass(cls, "HV " + key + "  /  " + title)
                made.append(n)
                n.SetAttribute(TAG + "Case", key)
                n.SetAttribute(TAG + "Role", role)
                nodes[role] = n
                return n

            def model(role, poly, name, color):
                if role in nodes:
                    n = nodes[role]
                    if not rebuild or role not in NAMES + ["cut"]:
                        return
                else:
                    n = add("vtkMRMLModelNode", role, name)
                n.SetAttribute(TAG + "Version", "2")
                n.SetAttribute(TAG + "Section", "0")
                n.SetAndObservePolyData(poly)
                n.CreateDefaultDisplayNodes()
                d = n.GetDisplayNode()
                d.SetVisibility(False)
                d.SetColor(*[v / 255 for v in bytes.fromhex(color[1:])])
                d.SetBackfaceCulling(False)
                d.SetSliceIntersectionThickness(2 if role in ["A", "B", "rim"] else 1)
                d.SetSliceIntersectionOpacity(0.95 if role == "rim" else 0.7)
                d.SetAmbient(0.22)
                d.SetDiffuse(0.82)
                d.SetSpecular(0.14)
                d.SetPower(18)

            try:
                with np.load(file, allow_pickle=False) as src:
                    if "MRI" not in nodes:
                        image = vtk.vtkImageData()
                        image.SetDimensions(*info["shape"])
                        image.GetPointData().SetScalars(
                            numpy_to_vtk(src["scan"].ravel(order="F"), deep=True)
                        )
                        v = add("vtkMRMLScalarVolumeNode", "MRI", "Cardiac MRI")
                        v.SetAndObserveImageData(image)
                        v.SetOrigin(*info["origin"])
                        v.SetSpacing(*info["spacing"])
                        v.CreateDefaultDisplayNodes()
                        d = v.GetDisplayNode()
                        d.SetAndObserveColorNodeID("vtkMRMLColorTableNodeGrey")
                        low, high = info["window"]
                        d.AutoWindowLevelOff()
                        d.SetWindowLevel(high - low, (high + low) / 2)
                    if "Labels" not in nodes:
                        reference(
                            add(
                                "vtkMRMLSegmentationNode",
                                "Labels",
                                "MRI reference labels",
                            ),
                            nodes["MRI"],
                            src["labels"],
                        )
                    for j, (name, poly) in enumerate(
                        zip(NAMES, reconstruct(src["labels"], info)), 1
                    ):
                        model(name, poly, name, COLORS[j - 1])
                        if j == 2:
                            cut = cutaway(poly, info)
                            model("cut", cut, *EXTRA["cut"])
                    model(
                        "rim",
                        makeRim(src["ring"], info["scale"] * 0.0105),
                        *EXTRA["rim"]
                    )
                    for j, role in enumerate("AB"):
                        label, color = EXTRA[role]
                        model(
                            role,
                            surface(src["patch" + str(j)], src["faces"]),
                            label + "  #" + str(info["patches"][j]["id"]),
                            color,
                        )
            except Exception:
                for n in made:
                    d = n.GetDisplayNode()
                    self.scene.RemoveNode(n)
                    if d:
                        self.scene.RemoveNode(d)
                raise
        for n in existing:
            if (
                not n.IsA("vtkMRMLScalarVolumeNode")
                and n.GetDisplayNode()
                and n not in nodes.values()
            ):
                n.GetDisplayNode().SetVisibility(False)
        self.nodes, self.key = nodes, key
        self.sources = {k: nodes[k].GetPolyData() for k in NAMES + ["cut"]}
        self.clipKey = (None, None, False)
        boxes = np.array([self.sources[k].GetBounds() for k in NAMES]).reshape(-1, 3, 2)
        self.bounds = np.stack([boxes[:, :, 0].min(0), boxes[:, :, 1].max(0)], axis=1)
        self.focusPoints = np.concatenate(
            [vtk_to_numpy(self.sources[k].GetPoints().GetData()) for k in NAMES]
        )
        return info

    def display(
        self,
        layers,
        sliced,
        outline,
        showRim,
        patch,
        opacity,
        mode="Color",
        axis=None,
        fraction=0.5,
        flip=False,
    ):
        if not self.valid():
            return
        level = None if axis is None else self.sectionLevel(axis, fraction)
        if mode == "MRI":
            self.setSection(None, None, False)
            self.renderMRI(layers, axis, level, flip, opacity)
        else:
            self.hideVolume()
            self.setSection(axis, level, flip if axis is not None else False)
        seg = self.nodes["Labels"].GetDisplayNode()
        seg.SetVisibility3D(False)
        seg.SetVisibility2D(bool(outline))
        seg.SetVisibility(bool(outline))
        for j, name in enumerate(NAMES, 1):
            seg.SetSegmentVisibility("HV" + str(j), name in layers)
        for role, node in self.nodes.items():
            if role in ("MRI", "Labels"):
                continue
            d = node.GetDisplayNode()
            isLayer = role in NAMES
            visible = role in layers if isLayer else False
            sliceOn = False
            if role == NAMES[1]:
                visible = visible and not sliced
            if role == "cut":
                visible = sliced and NAMES[1] in layers
            if role == "rim":
                visible = showRim
                sliceOn = visible
            if role in ("A", "B"):
                visible = role in patch
                sliceOn = visible and outline
            mod = d.StartModify()
            if isLayer or role == "cut":
                if mode == "MRI":
                    visible = False
                color = COLORS[NAMES.index(role)] if isLayer else COLORS[1]
                if mode == "Ivory":
                    color = "#edc8a1"
                d.SetColor(*[x / 255 for x in bytes.fromhex(color[1:])])
            d.SetVisibility3D(visible)
            d.SetVisibility2D(sliceOn)
            d.SetVisibility(visible or sliceOn)
            d.SetOpacity(
                opacity
                if isLayer or role == "cut"
                else (0.64 if role == "B" and patch == "AB" else 1.0)
            )
            d.EndModify(mod)

    def locate(self, focus):
        info = self.index[self.key]
        center = info["start"] if focus else info["target"]
        for name, orientation in (
            ("Red", "Axial"),
            ("Green", "Coronal"),
            ("Yellow", "Sagittal"),
        ):
            c = self.scene.GetSingletonNode(name, "vtkMRMLSliceCompositeNode")
            if c:
                c.SetBackgroundVolumeID(self.nodes["MRI"].GetID())
                c.SetForegroundVolumeID(None)
                c.SetLabelVolumeID(None)
            sn = self.scene.GetSingletonNode(name, "vtkMRMLSliceNode")
            if not sn:
                continue
            sn.SetOrientation(orientation)
            w, h, _ = sn.GetDimensions()
            extent = info["scale"] * (1.00 if focus else 1.97)
            ratio = max(1, w) / max(1, h)
            sn.SetFieldOfView(
                extent * max(1, ratio),
                extent * max(1, 1 / ratio),
                sn.GetFieldOfView()[2],
            )
            sn.JumpSliceByCentering(*center)
            sn.UpdateMatrices()

    def aim(self, view, camera, focus, ratio=1, preset="Oblique"):
        info = self.index[self.key]
        view.SetBackgroundColor(0.046, 0.064, 0.09)
        view.SetBackgroundColor2(0.046, 0.064, 0.09)
        view.SetAxisLabelsVisible(False)
        view.SetBoxVisible(False)
        view.SetRenderMode(1)
        target = np.array(info["start"] if focus else info["target"])
        direction = np.array([-0.35, 1, 0.45] if self.key == "034" else [0.42, 1, 0.18])
        direction = np.array(
            {
                "Front": [0, 1, 0],
                "Back": [0, -1, 0],
                "Right": [1, 0, 0],
                "Left": [-1, 0, 0],
                "Top": [0, 0, 1],
            }.get(preset, direction)
        )
        up = np.array([0, 1, 0] if preset == "Top" else [0, 0, 1])
        direction = direction / np.linalg.norm(direction)
        right = np.cross(-direction, up)
        right /= np.linalg.norm(right)
        up = np.cross(right, -direction)
        ratio = max(0.1, ratio)
        if focus:
            scale = info["scale"] * 0.51 * max(1, 1 / ratio)
        else:
            # Center the projection, allowing for the real aspect ratio of the panel.
            target = self.bounds.mean(1)
            basis = np.column_stack([right, up])
            xy = (self.focusPoints - target) @ basis
            lower, upper = xy.min(axis=0), xy.max(axis=0)
            target += basis @ ((lower + upper) / 2)
            width, height = upper - lower
            scale = 0.59 * max(height, width / ratio)
        view.SetFieldOfView(scale)
        camera.SetFocalPoint(*target)
        camera.SetPosition(
            *(target + direction / np.linalg.norm(direction) * 4 * info["scale"])
        )
        camera.SetViewUp(*up)
        camera.OrthogonalizeViewUp()
        camera.ParallelProjectionOn()
        camera.SetParallelScale(scale)
        camera.SetClippingRange(1, info["scale"] * 9)

    def ensureVolume(self):
        if self.vr and all(n.GetScene() for n in self.vr):
            return self.vr
        types = (
            "vtkMRMLScalarVolumeNode",
            "vtkMRMLGPURayCastVolumeRenderingDisplayNode",
            "vtkMRMLVolumePropertyNode",
        )
        fields = ("Masked MRI", "MRI ray cast", "MRI transfer")
        created = []
        try:
            for t, name in zip(types, fields):
                n = next(
                    (n for n in self.extras(t) if n.GetAttribute(TAG + "View") == name),
                    None,
                )
                if n is None:
                    n = self.scene.AddNewNodeByClass(t, "HV / " + name)
                    if not n:
                        raise RuntimeError("Enable Volume Rendering in Slicer.")
                    n.SetAttribute(TAG + "View", name)
                    created.append(n)
                if name == "Masked MRI":
                    v = n
                elif name == "MRI ray cast":
                    d = n
                else:
                    prop = n
            d.SetVisibility(False)
            if not v.GetDisplayNode():
                v.CreateDefaultDisplayNodes()
            d.SetAndObserveVolumePropertyNodeID(prop.GetID())
            if not v.HasDisplayNodeID(d.GetID()):
                v.AddAndObserveDisplayNodeID(d.GetID())
            d.SetFollowVolumeDisplayNode(False)
            self.vr = (v, d, prop)
            self.maskKey = None
            return self.vr
        except Exception:
            for n in created:
                self.scene.RemoveNode(n)
            raise

    def extras(self, cls):
        for i in range(self.scene.GetNumberOfNodesByClass(cls)):
            n = self.scene.GetNthNodeByClass(i, cls)
            if n.GetAttribute(TAG + "View"):
                yield n

    def hideVolume(self):
        for d in self.extras("vtkMRMLGPURayCastVolumeRenderingDisplayNode"):
            d.SetVisibility(False)

    def renderMRI(self, layers, axis, level, flip, opacity):
        # Derived volume for display only. Background and excluded voxels stay zero.
        v, d, p = self.ensureVolume()
        info = self.index[self.key]
        axisIndex = (
            None
            if axis is None
            else int(np.floor((level - info["origin"][axis]) / info["spacing"][axis]))
        )
        signature = (self.key, tuple(layers), axis, axisIndex, flip)
        if self.maskKey != signature:
            if self.voxelCase != self.key:
                with np.load(self.root / (self.key + ".npz")) as src:
                    self.labels = src["labels"]
                    data = src["scan"]
                    low, high = np.percentile(data[self.labels > 0], [1, 99.8])
                    self.intensity = np.clip(
                        1 + (data - low) * (254 / max(high - low, 1)), 1, 255
                    ).astype(np.uint8)
                    self.voxelCase = self.key
            take = np.array([0] + [int(k in layers) for k in NAMES], dtype=np.uint8)
            raw = self.intensity * take[self.labels]
            if axis is not None:
                block = np.swapaxes(raw, 0, axis)
                count = max(0, min(len(block), axisIndex + 1))
                if flip:
                    block[:count] = 0
                else:
                    block[count:] = 0
            img = vtk.vtkImageData()
            img.SetDimensions(*raw.shape)
            img.GetPointData().SetScalars(numpy_to_vtk(raw.ravel(order="F"), deep=True))
            v.SetSpacing(*info["spacing"])
            v.SetOrigin(*info["origin"])
            v.SetAndObserveImageData(img)
            v.SetAttribute(TAG + "Source", self.key)
            self.maskKey = signature
        prop = p.GetVolumeProperty()
        rgb = prop.GetRGBTransferFunction(0)
        alpha = prop.GetScalarOpacity(0)
        rgb.RemoveAllPoints()
        alpha.RemoveAllPoints()
        for value, color, a in [
            (0, (0, 0, 0), 0),
            (1, (0.32, 0.13, 0.11), 0.025),
            (52, (0.53, 0.25, 0.17), 0.075),
            (117, (0.79, 0.46, 0.31), 0.21),
            (186, (1, 0.78, 0.56), 0.45),
            (255, (1, 0.95, 0.84), 0.78),
        ]:
            rgb.AddRGBPoint(value, *color)
            alpha.AddPoint(value, a * opacity)
        prop.SetInterpolationTypeToLinear()
        prop.SetScalarOpacityUnitDistance(1.0)
        prop.ShadeOn()
        prop.SetAmbient(0.26)
        prop.SetDiffuse(0.82)
        prop.SetSpecular(0.16)
        prop.SetSpecularPower(14.0)
        p.Modified()
        d.SetVisibility(bool(layers))

    def sectionLevel(self, axis, fraction):
        # Slider sweeps the occupied extent. Its midpoint is the estimated contact.
        b = self.bounds[axis]
        center = np.clip(self.index[self.key]["start"][axis], *b)
        return float(np.interp(fraction, [0, 0.5, 1], [b[0] - 1.0, center, b[1] + 1.0]))

    def setSection(self, axis, level, flip):
        token = (axis, level, flip)
        if self.clipKey == token:
            return
        for role, source in self.sources.items():
            self.nodes[role].SetAttribute(TAG + "Section", "0" if axis is None else "1")
            self.nodes[role].SetAndObservePolyData(
                source if axis is None else section(source, axis, level, flip)
            )
        self.clipKey = token

    def alignSlice(self, axis, level):
        tag = ("Yellow", "Green", "Red")[axis]
        s = self.scene.GetSingletonNode(tag, "vtkMRMLSliceNode")
        if s:
            xyz = [s.GetSliceToRAS().GetElement(i, 3) for i in range(3)]
            xyz[axis] = level
            s.JumpSliceByCentering(*xyz)
            s.UpdateMatrices()
