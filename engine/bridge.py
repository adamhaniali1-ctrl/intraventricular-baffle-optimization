"""Slicer 5.12 worker. No GUI, network listeners, remote Python or data uploads."""

import json, sys
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import vtk_to_numpy
import MRMLCorePython as mrml
import vtkSlicerVolumeRenderingModuleMRMLPython as vr
import Workspace as base, RimReview, loft

root = Path(__file__).resolve().parent


def pack(f, mesh, origin):
    a = vtk_to_numpy(mesh.GetPoints().GetData()) - origin
    b = vtk_to_numpy(mesh.GetPointData().GetNormals())
    ids = vtk_to_numpy(mesh.GetPolys().GetConnectivityArray())
    assert (
        len(ids) == mesh.GetNumberOfCells() * 3
        and np.isfinite(b).all()
        and ids.max() < len(a)
    )
    f.write(np.array([len(a), len(ids)], "<u4").tobytes())
    f.write(np.column_stack((a, b)).astype("<f4").tobytes())
    f.write(ids.astype("<u4").tobytes())


def window(mesh, rim, n):
    # Crop a local channel for the separate explainer view only. Keep
    # the two uncut blood-pool meshes in the packet for reference.
    p = vtk.vtkPoints()
    for q in rim:
        p.InsertNextPoint(*q)
    loop = vtk.vtkImplicitSelectionLoop()
    loop.SetLoop(p)
    loop.AutomaticNormalGenerationOff()
    loop.SetNormal(*n)
    region = vtk.vtkImplicitBoolean()
    region.SetOperationTypeToIntersection()
    region.AddFunction(loop)
    for sign in [-1, 1]:
        plane = vtk.vtkPlane()
        plane.SetNormal(*(sign * n))
        plane.SetOrigin(
            *(rim.mean(0) + sign * n * max(3, np.ptp(rim, axis=0).max() * 0.28))
        )
        region.AddFunction(plane)
    clip = vtk.vtkClipPolyData()
    clip.SetInputData(mesh)
    clip.SetClipFunction(region)
    norm = vtk.vtkPolyDataNormals()
    norm.SetInputConnection(clip.GetOutputPort())
    norm.SplittingOff()
    norm.Update()
    return norm.GetOutput()


def run(key, dest):
    s = mrml.vtkMRMLScene()
    s.RegisterNodeClass(vr.vtkMRMLVolumePropertyNode())
    s.RegisterNodeClass(vr.vtkMRMLGPURayCastVolumeRenderingDisplayNode())
    w = base.Workspace(s, root / "Cases")
    info = w.activate(key)
    review = RimReview.RimReview(w, base)
    review.load()
    if not review.available:
        raise ValueError("MRI model withheld the outline")
    origin = np.array(w.nodes["MRI"].GetOrigin())
    image = w.nodes["MRI"].GetImageData()
    vox = vtk_to_numpy(image.GetPointData().GetScalars())
    with np.load(root / "Cases" / (key + ".npz")) as z:
        labels = z["labels"]
        assert np.array_equal(vox, z["scan"].ravel(order="F"))
    assert w.nodes["Labels"].GetSegmentation().GetNumberOfSegments() == 8
    stress = json.loads((root / "Scenarios" / (key + ".json")).read_text())
    assert stress["case"] == key and stress["digest"] == review.result["source_sha256"]
    assert len(stress["samples"]) == 22
    ch = review.result["conditional_shape"]
    width = np.ptp(review.ranges, axis=1)
    shift = review.result["location_stress"]["max_movement_mm"]
    settings = (width, np.array(ch["direction_vectors"]), shift)
    with open(dest / "volume", "wb") as f:
        f.write(vox.astype("<f4").tobytes())
        f.write(labels.astype("u1").ravel(order="F").tobytes())
    with open(dest / "reference", "wb") as f:
        for name in base.NAMES:
            pack(f, w.sources[name], origin)
    scenarios = [dict(name="Primary", kind="primary", points=review.loop)] + stress[
        "samples"
    ]
    frames = []
    for i, item in enumerate(scenarios):
        folder = dest if i == 0 else dest / str(i)
        folder.mkdir(exist_ok=True)
        rim = np.asarray(item["points"], float)
        if rim.shape != (64, 3) or not np.isfinite(rim).all():
            raise ValueError("Invalid alternate rim")
        g = loft.build(info, labels, rim, settings)
        meta = make(folder, key, w, image, info, review, origin, g)
        meta.update(index=i, name=item["name"], kind=item["kind"])
        frames.append(meta)
        print(key, i, item["name"], round(meta["span"], 2), g["fac"], flush=True)
    # Keep summaries separate from raw case outputs for reproducible scoring.
    for i, meta in enumerate(frames):
        folder = dest if i == 0 else dest / str(i)
        (folder / "study").write_text(
            json.dumps(meta, allow_nan=False, separators=(",", ":"))
        )


def make(dest, key, w, image, info, review, origin, g):
    a = g["start"]
    b = g["end"].mean(0)
    D = np.linalg.norm(b - a)
    # Keep one canonical float32 copy for both the display rim and all inlets.
    points = (g["rings"] - origin.astype("f")).astype("<f4")
    centers = (g["centers"] - origin.astype("f")).astype("<f4")
    tri, _ = loft.tessellate()
    # Independent VTK check counts only the two end boundaries; reject
    # nonmanifold edges even if they are not visible from the initial angle.
    for obj in points:
        mesh = base.surface(obj.reshape(-1, 3), tri)
        edges = vtk.vtkFeatureEdges()
        edges.SetInputData(mesh)
        edges.FeatureEdgesOff()
        edges.ManifoldEdgesOff()
        edges.NonManifoldEdgesOn()
        edges.BoundaryEdgesOn()
        edges.Update()
        if edges.GetOutput().GetNumberOfCells() != 128:
            raise ValueError("Port check failed")
    with open(dest / "anatomy", "wb") as f:
        for name in base.NAMES[:2]:
            pack(f, window(w.sources[name], g["rim"], g["n"]), origin)
    with open(dest / "catalog", "wb") as f:
        f.write(points.tobytes())
        f.write(centers.tobytes())
        f.write(g["flags"].astype("u1").tobytes())
    ch = review.result["conditional_shape"]
    band = (
        np.array(ch["center_ras_mm"])
        - origin
        + np.array(ch["direction_vectors"])[:, None] * review.ranges[..., None]
    )
    meta = dict(
        study=key,
        engine="3D Slicer 5.12 · MRML / VTK " + vtk.vtkVersion.GetVTKVersion(),
        shape=list(image.GetDimensions()),
        spacing=list(w.nodes["MRI"].GetSpacing()),
        origin=origin.tolist(),
        window=info["window"],
        layers=base.NAMES,
        scan=info["sha256"],
        source=review.result["source_sha256"],
        dimensions=[49, 64],
        start=(a - origin).tolist(),
        end=(b - origin).tolist(),
        length=D,
        span=RimReview.measure(g["rim"])[2],
        area=RimReview.measure(g["rim"])[0],
        rim=points[0, 0].tolist(),
        outlet=points[0, -1].tolist(),
        contact=(review.contact - origin).tolist(),
        spread=band.tolist(),
        basis=[g[k].tolist() for k in ("u", "v", "n")],
        axis=((b - a) / D).tolist(),
        rows=g["rows"],
        nSamples=49 * 64 * 3,
        geometry="Uncertainty-adjusted loft 2",
        status="Estimated VSD · Unverified research geometry",
    )
    return meta


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
