"""Run using 3D Slicer's PythonSlicer with the application MRML libraries."""

import sys
import numpy as np
import vtk, MRMLCorePython as m, MRMLLogicPython as logic
from pathlib import Path
from vtk.util.numpy_support import vtk_to_numpy

root = Path(__file__).resolve().parents[1] / "Module" / "Resources"
sys.path.insert(0, str(root))
from Workspace import Workspace, NAMES
import vtkSlicerVolumeRenderingModuleMRMLPython as vr

s = m.vtkMRMLScene()
s.RegisterNodeClass(vr.vtkMRMLVolumePropertyNode())
s.RegisterNodeClass(vr.vtkMRMLGPURayCastVolumeRenderingDisplayNode())
m.vtkMRMLSliceNode.AddDefaultSliceOrientationPresets(s)
ll = logic.vtkMRMLLayoutLogic()
ll.SetMRMLScene(s)
ll.GetLayoutNode().SetViewArrangement(16)
for name in ("Red", "Yellow", "Green"):
    n = m.vtkMRMLSliceCompositeNode()
    n.SetSingletonTag(name)
    s.AddNode(n)
view = s.GetSingletonNode("1", "vtkMRMLViewNode")
cam = s.AddNewNodeByClass("vtkMRMLCameraNode", "Camera")
cam.SetLayoutName("1")
ref = s.AddNewNodeByClass("vtkMRMLModelNode", "Unrelated")
ref.CreateDefaultDisplayNodes()
w = Workspace(s, root / "Cases")
for i, k in enumerate(["034", "000", "025", "035", "034"]):
    info = w.activate(k)
    n = w.nodes
    assert len(n) == 14 and w.valid()
    with np.load(root / "Cases" / (k + ".npz")) as x:
        assert all(np.isfinite(x[a]).all() for a in x.files)
        assert np.array_equal(
            x["scan"].ravel(order="F"),
            vtk_to_numpy(n["MRI"].GetImageData().GetPointData().GetScalars()),
        )
        assert len(np.unique(x["labels"])) == 9
    with np.load(root / "Cases" / (k + ".npz")) as src:
        labels = src["labels"]
        seg = n["Labels"].GetSegmentation()
        assert seg.GetNumberOfSegments() == 8
        for j, name in enumerate(NAMES, 1):
            segment = seg.GetSegment("HV" + str(j))
            label = segment.GetRepresentation("Binary labelmap")
            assert segment.GetLabelValue() == j
            assert np.array_equal(
                vtk_to_numpy(label.GetPointData().GetScalars()), labels.ravel(order="F")
            )
            mx = vtk.vtkMatrix4x4()
            label.GetImageToWorldMatrix(mx)
            for a in range(3):
                assert np.allclose(
                    [mx.GetElement(a, a), mx.GetElement(a, 3)],
                    [info["spacing"][a], info["origin"][a]],
                )
            pts = np.argwhere(labels == j)
            truebox = np.array(info["origin"])[:, None] + np.array(info["spacing"])[
                :, None
            ] * np.stack([pts.min(0) - 0.5, pts.max(0) + 0.5], axis=1)
            box = np.asarray(w.sources[name].GetBounds()).reshape(3, 2)
            assert (
                np.max(np.abs(box - truebox) / np.array(info["spacing"])[:, None]) < 1.2
            ), (k, name, box, truebox)
            edges = vtk.vtkFeatureEdges()
            edges.SetInputData(w.sources[name])
            edges.FeatureEdgesOff()
            edges.ManifoldEdgesOff()
            edges.NonManifoldEdgesOff()
            edges.Update()
            assert edges.GetOutput().GetNumberOfCells() == 0
        for axis in range(3):
            for flip in (True, False):
                w.display(NAMES, False, True, False, "", 1.0, "Ivory", axis, 0.5, flip)
                z = w.sectionLevel(axis, 0.5)
                assert abs(z - info["start"][axis]) < 0.001
                w.alignSlice(axis, z)
                for name in NAMES:
                    p = n[name].GetPolyData()
                    if p.GetNumberOfPoints():
                        a, b = p.GetBounds()[2 * axis : 2 * axis + 2]
                        assert a >= z - 0.001 if flip else b <= z + 0.001
        for axis in [None, 1]:
            w.display(NAMES[:2], False, True, False, "", 0.8, "MRI", axis, 0.5, False)
            v, d, prop = w.vr
            assert (
                d.GetVisibility()
                and d.GetVolumeNode() == v
                and d.GetVolumePropertyNode() == prop
            )
            arr = vtk_to_numpy(v.GetImageData().GetPointData().GetScalars()).reshape(
                labels.shape, order="F"
            )
            expected = (labels == 1) | (labels == 2)
            if axis is not None:
                expected[
                    :,
                    int(
                        np.floor(
                            (info["start"][axis] - info["origin"][axis])
                            / info["spacing"][axis]
                        )
                    )
                    + 1 :,
                    :,
                ] = False
            assert np.array_equal(arr > 0, expected)
        w.display(NAMES, False, True, False, "", 1.0)
        assert not d.GetVisibility()
        assert all(w.sources[name] == n[name].GetPolyData() for name in NAMES)
        assert np.array_equal(
            src["scan"].ravel(order="F"),
            vtk_to_numpy(n["MRI"].GetImageData().GetPointData().GetScalars()),
        )
    print(
        k,
        "Stage 2 labels, bounds, closed edges, sections, MRI volume passed",
        flush=True,
    )
    for preset in ("Front", "Top", "Back", "Oblique", "Right", "Left"):
        camera = cam.GetCamera()
        for ratio in (0.37, 1.4):
            w.aim(view, camera, False, ratio, preset)
            delta = w.focusPoints - np.array(camera.GetFocalPoint())
            up = np.array(camera.GetViewUp())
            right = np.cross(camera.GetDirectionOfProjection(), up)
            assert np.abs(delta @ up).max() < camera.GetParallelScale()
            assert np.abs(delta @ right).max() < camera.GetParallelScale() * ratio
    for focus in (True, False):
        w.locate(focus)
        w.aim(view, cam.GetCamera(), focus)
        for tag in ("Red", "Yellow", "Green"):
            c = s.GetSingletonNode(tag, "vtkMRMLSliceCompositeNode")
            assert c.GetBackgroundVolumeID() == n["MRI"].GetID()
            mat = s.GetSingletonNode(tag, "vtkMRMLSliceNode").GetSliceToRAS()
            assert np.allclose(
                [mat.GetElement(j, 3) for j in range(3)],
                info["start" if focus else "target"],
            )
    for patch in ("A", "B", "AB", ""):
        w.display(NAMES, True, True, True, patch, 0.65)
        for role in "AB":
            assert n[role].GetDisplayNode().GetVisibility() == (role in patch)
        assert n["cut"].GetDisplayNode().GetVisibility3D()
        assert not n[NAMES[1]].GetDisplayNode().GetVisibility3D()
        assert n["Labels"].GetDisplayNode().GetVisibility2D()
        assert all(
            not node.GetDisplayNode().GetVisibility()
            for node in w.managed()
            if node.IsA("vtkMRMLModelNode") and node not in n.values()
        )
    w.display(NAMES, False, False, False, "", 1)
    assert not n["rim"].GetDisplayNode().GetVisibility()
    assert n[NAMES[1]].GetDisplayNode().GetVisibility3D()
    assert s.GetNumberOfNodesByClass("vtkMRMLModelNode") == min(i + 1, 4) * 12 + 1
    print(k, "OK", n["cut"].GetPolyData().GetNumberOfCells(), "triangles", flush=True)
assert ref.GetDisplayNode().GetVisibility()
s.RemoveNode(w.nodes["rim"])
assert not w.valid()
w.activate("034")
assert w.valid()
print(
    "Case switching, slice geometry, camera, visibility, node repair, data integrity passed."
)
from RimReview import RimReview, measure
import json

review = RimReview(w, sys.modules["Workspace"])
for k in ["034", "000", "025", "035", "034"]:
    info = w.activate(k)
    review.load()
    assert review.available and len(review.loop) == 64
    assert np.allclose(review.metrics["RimNet"], measure(review.loop))
    for mode in ["RimNet", "Contact", "Compare"]:
        review.style = mode
        review.updateFrame()
        w.display(NAMES, False, True, False, "", 0.22)
        review.spread = True
        review.display()
        assert bool(w.nodes["rim"].GetDisplayNode().GetVisibility()) == (
            mode != "RimNet"
        )
        assert bool(review.nodes["MRI rim"].GetDisplayNode().GetVisibility()) == (
            mode != "Contact"
        )
        assert bool(review.nodes["Shape spread"].GetDisplayNode().GetVisibility()) == (
            mode != "Contact"
        )
        for side in ["Face", "Reverse", "Edge"]:
            review.side = side
            review.aim(view, cam.GetCamera(), 0.8)
            assert (np.array(cam.GetCamera().GetDirectionOfProjection()) @ review.z) * (
                -1 if side == "Reverse" else 1
            ) < -0.9999
            for idx in ([0] if side != "Edge" else range(len(review.points))):
                review.index = idx
                review.updateMarker()
                review.planes()
                assert bool(
                    review.nodes["Edge sample"].GetDisplayNode().GetVisibility()
                ) == (side == "Edge")
                for tag in ("Red", "Green", "Yellow"):
                    M = s.GetSingletonNode(tag, "vtkMRMLSliceNode").GetSliceToRAS()
                    mat = np.array(
                        [[M.GetElement(i, j) for j in range(4)] for i in range(3)]
                    )
                    assert np.allclose(
                        mat[:, 3],
                        (
                            review.point
                            if side == "Edge" and tag != "Red"
                            else review.center
                        ),
                    )
                    assert np.allclose(mat[:, :3].T @ mat[:, :3], np.eye(3), atol=1e-6)
                    assert abs(np.linalg.det(mat[:, :3]) - 1) < 1e-6
        review.hide()
        assert all(
            not n.GetDisplayNode().GetVisibility() for n in review.nodes.values()
        )
    print(
        k,
        "RimNet area / perimeter / span",
        review.metrics["RimNet"].round(2),
        "edge planes verified",
        flush=True,
    )
    assert s.GetNumberOfNodesByClass("vtkMRMLModelNode") == 4 * 12 + 1 + 3
    try:
        review.validate(k, dict(review.result, case="unknown"))
    except ValueError:
        pass
    else:
        raise AssertionError("cross-case result accepted")
    review.load(dict(review.result, status="review", loop_ras_mm=None))
    assert review.style == "Contact" and not review.available
    review.display()
    assert not review.node("MRI rim").GetDisplayNode().GetVisibility()
    review.hide()
assert np.allclose(
    measure(np.array([[0, 0, 1], [4, 0, 1], [4, 3, 1], [0, 3, 1]])), [12, 14, 5]
)
print(
    "Stage 3 measurements, overlays, case identity, review fallback, slice planes and camera passed."
)
from BaffleSearch import BaffleView, Search, STRIPS, COLUMNS, boundary


def edgeCount(mesh):
    e = vtk.vtkFeatureEdges()
    e.SetInputData(mesh)
    e.BoundaryEdgesOn()
    e.NonManifoldEdgesOn()
    e.FeatureEdgesOff()
    e.ManifoldEdgesOff()
    e.Update()
    return e.GetOutput().GetNumberOfCells()


bv = BaffleView(w, sys.modules["Workspace"])
nBefore = s.GetNumberOfNodesByClass("vtkMRMLModelNode")
for k in ("034", "000", "025", "035"):
    info = w.activate(k)
    review.load()
    for source, r in [("RimNet", review.loop), ("Contact", review.contact)]:
        bv.load(source, r)
        g = bv.g
        assert len(g.unique) >= 250 and g.count == 3381
        assert len(np.unique(g.unique)) == len(g.unique)
        assert np.isfinite(g.skin).all() and g.skin.shape == (288, STRIPS, COLUMNS, 3)
        assert np.array_equal(g.skin[:, :, [0, -1]], g.floor[:, :, [0, -1]])
        assert (
            g.vertexError.max() < 0.001
            and (g.volume > 0).all()
            and (g.lumenArea > 0).all()
        )
        assert np.allclose((g.rail - g.start) @ g.axis, g.t * g.length, atol=0.0001)
        assert np.isfinite(g.midError).all() and np.isfinite(g.offset).all()
        for broken in [g.faces[1:], g.faces.copy(), np.vstack([g.faces, g.faces[0]])]:
            broken = broken.copy()
            broken[8] = broken[8, ::-1] if len(broken) == len(g.faces) else broken[8]
            try:
                boundary.check_edges(broken, g.portEdges)
            except ValueError:
                pass
            else:
                raise AssertionError("missed topology error")
        for j in (2, g.a, g.b):
            v = boundary.vertices(g, j)
            assert edgeCount(sys.modules["Workspace"].surface(v, g.faces)) == 96
            assert edgeCount(sys.modules["Workspace"].surface(v, g.closed)) == 0
        assert np.allclose(g.start, r.mean(0) if source == "RimNet" else info["start"])
        assert np.all(np.einsum("bijk,k->bij", np.diff(g.skin, axis=1), g.axis) > 0)
        assert np.all(g.area > 0) and (g.path >= g.length - 1e-8).all()
        assert g.a != g.b and g.bad[g.a] == g.bad.min()
        assert g.distance(g.a)[g.b] > 0.04 * g.length
        for sort in range(5):
            for family in range(6):
                ids = g.order(sort, family, g.a)
                assert len(ids) > 0 and (g.family[ids] == family).all()
                key = (g.bad, g.path, g.area, -g.width[:, 24], -g.distance(g.a))[sort]
                assert np.all(np.diff(key[ids]) >= 0)
        for j in g.unique:
            assert len(g.conflicts(j)) == g.bad[j]
        for mode in ("AB", "B", "A", ""):
            w.display(NAMES, True, True, source == "Contact", mode, 0.19)
            bv.draw(mode)
            for slot, j in (("A", g.a), ("B", g.b)):
                n = w.nodes[slot]
                assert bool(n.GetDisplayNode().GetVisibility()) == (slot in mode)
                assert n.GetAttribute("VSDBafflePlanning.Anchor") == source
                assert np.allclose(
                    vtk_to_numpy(n.GetPolyData().GetPoints().GetData()),
                    g.skin[j].reshape(-1, 3),
                )
            for node in bv.overlays():
                if node.GetAttribute(bv.tag) == "MRI start":
                    assert bool(node.GetDisplayNode().GetVisibility()) == (
                        source == "RimNet"
                    )
        for layer in ("Support", "Passage", "Patch", "Joined"):
            bv.layer = layer
            w.display(NAMES, True, True, True, "B", 0.2)
            bv.draw("B")
            bv.draw("B")
            seen = {
                n.GetAttribute(bv.tag)
                for n in bv.overlays()
                if n.GetDisplayNode().GetVisibility()
            }
            assert ("B RV boundary estimate" in seen) == (
                layer in ("Support", "Joined")
            )
            assert ("B passage" in seen) == (layer == "Passage")
            assert bool(w.nodes["B"].GetDisplayNode().GetVisibility()) == (
                layer in ("Patch", "Joined")
            )
            assert not any(t.startswith("A ") for t in seen)
        bv.markBad = True
        bv.station = True
        bv.isolate = True
        g.b = int(g.order()[-1])
        w.display(NAMES, True, True, source == "Contact", "AB", 0.22)
        bv.draw("AB")
        assert not w.nodes["cut"].GetDisplayNode().GetVisibility()
        assert any(
            n.GetAttribute(bv.tag) == "B outside RV"
            and n.GetDisplayNode().GetVisibility()
            for n in bv.overlays()
        )
        bv.aim(view, cam.GetCamera(), 1.4)
        for pos in (0, 12, 24, 36, 48):
            bv.pos = pos
            bv.drawStation("AB")
            bv.planes()
            mat = s.GetSingletonNode("Red", "vtkMRMLSliceNode").GetSliceToRAS()
            center = np.array([mat.GetElement(i, 3) for i in range(3)])
            assert abs((g.rail[g.b, pos] - center) @ g.axis) < 1e-4
        bv.hide()
        assert not any(n.GetDisplayNode().GetVisibility() for n in bv.overlays())
        assert s.GetNumberOfNodesByClass("vtkMRMLModelNode") <= nBefore + 24
        print(
            k,
            source,
            len(g.unique),
            "distinct. All 288 verified. Min outside",
            g.bad.min(),
            "#003 outside",
            g.bad[2],
            "near",
            g.ambiguous[2].sum(),
            "max vertex and midpoint errors",
            g.vertexError[2].max(),
            g.midError[2].max(),
            flush=True,
        )
print(
    "Stage 4.5 search, seams, topology, layers, mask sampling, sorting, cases and sections passed."
)

import FlowReview as fr, PlanExport as pe, BaffleSearch as bs
import tempfile, json, csv

# Unit disk has exact unit-forcing solution (1-r^2)/4.
errs = []
for n in (25, 65, 129):
    x = np.linspace(-1, 1, n)
    y = np.sqrt(1 - x * x)[None]
    errs.append(float(abs(fr.conductance(-y, y, np.array([2.0]))[0] / (np.pi / 8) - 1)))
assert errs[0] < 0.03 and errs[0] > errs[1] > errs[2] and errs[2] < 0.003
assert np.allclose(
    fr.conductance(-2 * y, 2 * y, np.array([4.0])),
    16 * fr.conductance(-y, y, np.array([2.0])),
)
assert np.array_equal(
    fr.pareto(np.array([1, 1, 2, 2, 3]), np.array([4, 4, 2, 4, 1])), [1, 1, 1, 0, 1]
)
grid = np.array([[[i, j, 0] for i in range(5)] for j in range(8)], float)
assert max(pe.flatPattern(grid)[1]) < 1e-8
print("Circular unit duct errors", errs, flush=True)
mapper = fr.Map(bv, bs.boundary, bs.tube)
for k in ("025", "034", "000", "035"):
    info = w.activate(k)
    review.load()
    for source, r in [("RimNet", review.loop), ("Contact", review.contact)]:
        bv.load(source, r)
        g = bv.g
        if k == "025":
            g.b = 2
        model = fr.Analysis(g)
        assert np.all(model.pressure[:, -1] == 0) and np.all(
            np.diff(model.pressure, axis=1) < 0
        )
        assert np.allclose(model.speed * g.lumenArea, 15)
        v = model.speed.copy()
        p = model.pressure.copy()
        model.setRate(30)
        assert np.allclose(model.speed, 2 * v) and np.allclose(model.pressure, 2 * p)
        model.setRate(15)
        for weight in (0, 50, 100):
            ids = model.rank(weight)
            assert np.all(np.diff(model.score[ids]) >= 0)
            if weight == 0:
                assert np.isclose(model.ml[ids[0]], model.ml[g.unique].min())
            if weight == 100:
                assert np.isclose(model.loss[ids[0]], model.loss[g.unique].min())
        assert len(model.rank(strict=True)) == sum(g.bad[g.unique] == 0)
        assert set(model.rank(frontOnly=True)) == set(np.flatnonzero(model.front))
        for mode, series in enumerate([None, model.loss, model.ml, g.bad, model.peak]):
            ids = model.rank(mode=mode)
            if mode:
                assert np.all(np.diff(series[ids]) >= 0)
        model.rank()
        for field, j in [(0, g.a), (1, g.b)]:
            bv.hide()
            hi = mapper.draw(model, j, field, 24)
            n = next(
                n
                for n in bv.overlays()
                if n.GetAttribute(bv.tag) == "Section estimates"
            )
            assert n.GetDisplayNode().GetScalarVisibility()
            assert np.isclose(n.GetDisplayNode().GetScalarRange()[1], hi)
            u = vtk_to_numpy(n.GetPolyData().GetPointData().GetScalars())
            assert len(u) == 2352 and np.allclose(
                u[:1225:25], (model.speed, model.pressure)[field][j]
            )
            mapper.mark(model, j, 48)
        bv.hide()
        with tempfile.TemporaryDirectory() as td:
            dest = pe.export(td, model, bs, fr.RANKS)
            assert len(list(dest.glob("*.stl"))) == 4
            assert len(list(csv.DictReader((dest / "Candidates.csv").open()))) == len(
                g.unique
            )
            assert len(list(csv.DictReader((dest / "Sections.csv").open()))) == 98
            assert json.loads((dest / "Settings.json").read_text())["B"] == g.b + 1
            for pdf in dest.glob("*.pdf"):
                assert pdf.read_bytes().endswith(b"%%EOF\n")
            for stl in dest.glob("*.stl"):
                reader = vtk.vtkSTLReader()
                reader.SetFileName(str(stl))
                reader.Update()
                assert reader.GetOutput().GetNumberOfCells() == (
                    4608 if "passage" in stl.name else 2304
                )
        print(
            k,
            source,
            "frontier",
            int(model.front.sum()),
            "flow, ranking, MRML maps and export passed",
            flush=True,
        )
print("Stage 5 numerical, display and export checks passed.")
