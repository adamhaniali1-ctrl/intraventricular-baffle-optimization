"""MRI reading, common RAS grid, binary transfer and research label geometry."""

import gzip
import io
import json
import struct
import sys
import threading
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
import numpy as np
import nibabel as nib
import pydicom
from scipy import ndimage, sparse

SAMPLES = (34, 0, 25, 35)
MAX_VOX = 48_000_000
MAX_BYTES = 256 * 1024**2
NAMES = [
    "Background",
    "Left ventricle",
    "Right ventricle",
    "Left atrium",
    "Right atrium",
    "Aorta",
    "Pulmonary artery",
    "Superior vena cava",
    "Inferior vena cava",
]


class ImageError(Exception):
    pass


def check(ok, msg):
    if not ok:
        raise ImageError(msg)


def bounds(shape):
    check(
        len(shape) == 3
        and min(shape) > 1
        and max(shape) <= 1536
        and int(np.prod(shape, dtype=np.int64)) <= MAX_VOX,
        "Choose one 3D series up to 48 million voxels. Time series are unsupported.",
    )


def nifti(raw):
    try:
        if raw[:2] == bytes([31, 139]):
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
                raw = f.read(MAX_BYTES + 1)
        check(len(raw) <= MAX_BYTES, "NIfTI exceeds 256 MiB uncompressed.")
        image = nib.Nifti1Image.from_bytes(raw)
        bounds(image.shape)
        check(
            image.header.get_xyzt_units()[0] == "mm",
            "NIfTI spacing must use millimetres.",
        )
        check(
            image.header["sform_code"] or image.header["qform_code"],
            "Missing NIfTI orientation.",
        )
        check(
            image.get_data_dtype().kind in "iuf",
            "Use a scalar intensity or integer label image.",
        )
        return image.get_fdata(dtype=np.float32), image.affine
    except ImageError:
        raise
    except Exception as exc:
        raise ImageError(
            "Cannot decode this file. Choose a 3D NIfTI-1 volume (.nii or .nii.gz)."
        ) from exc


def dicom(blobs):
    try:
        check(len(blobs) >= 2, "Select all slices of one single-frame MR series.")
        records = []
        for blob in blobs:
            d = pydicom.dcmread(io.BytesIO(blob))
            check(
                d.Modality == "MR"
                and int(getattr(d, "NumberOfFrames", 1)) == 1
                and d.SamplesPerPixel == 1
                and d.PhotometricInterpretation == "MONOCHROME2",
                "Only single-frame MONOCHROME2 MR images are supported.",
            )
            check(
                not d.file_meta.TransferSyntaxUID.is_compressed,
                "Use uncompressed DICOM images.",
            )
            shape = (int(d.Columns), int(d.Rows), len(blobs))
            bounds(shape)
            tag = (
                d.StudyInstanceUID,
                d.SeriesInstanceUID,
                d.FrameOfReferenceUID,
                shape,
            )
            orient = np.asarray(d.ImageOrientationPatient, float).reshape(2, 3)
            spacing = np.asarray(d.PixelSpacing, float)
            if not records:
                key = tag
                base = orient
                step = spacing
                normal = np.cross(*base)
                check(
                    np.allclose(base @ base.T, np.eye(2), atol=1e-4) and min(step) > 0,
                    "Invalid DICOM axes.",
                )
            check(
                tag == key
                and np.allclose(base, orient, atol=1e-4)
                and np.allclose(step, spacing),
                "Select slices from exactly one series with matching geometry.",
            )
            point = np.asarray(d.ImagePositionPatient, float)
            records.append((float(point @ normal), point, d))
        records.sort(key=lambda t: t[0])
        delta = np.diff([r[0] for r in records])
        dz = float(np.median(delta))
        check(
            dz > 0
            and np.allclose(delta, dz, rtol=0.005, atol=0.01)
            and np.allclose(
                np.diff([r[1] for r in records], axis=0), normal * dz, atol=0.02
            ),
            "Missing, duplicated, tilted or unevenly spaced slices. Import one complete phase.",
        )
        affine = np.eye(4)
        affine[:3, :3] = np.stack(
            [base[0] * step[1], base[1] * step[0], normal * dz], axis=1
        )
        affine[:3, 3] = records[0][1]
        volume = np.empty(shape, np.float32)
        for k, (_, _, d) in enumerate(records):
            volume[:, :, k] = d.pixel_array.T.astype("f") * float(
                getattr(d, "RescaleSlope", 1)
            ) + float(getattr(d, "RescaleIntercept", 0))
        return volume, np.diag([-1, -1, 1, 1]) @ affine
    except ImageError:
        raise
    except Exception as exc:
        raise ImageError(
            "Invalid MR DICOM series. Check orientation, position, spacing and file type."
        ) from exc


def canonical(vol, affine, mask=None):
    bounds(vol.shape)
    check(
        np.isfinite(vol).all() and np.isfinite(affine).all(),
        "Nonfinite intensity or spatial transform.",
    )
    scales = np.linalg.norm(affine[:3, :3], axis=0)
    check(
        min(scales) > 0.02 and max(scales) < 30, "Implausible or missing voxel spacing."
    )
    basis = affine[:3, :3] / scales
    check(
        np.allclose(basis.T @ basis, np.eye(3), atol=0.001),
        "A sheared grid must be resampled first.",
    )
    if mask is not None:
        labels, other = mask
        check(
            labels.shape == vol.shape
            and np.allclose(other, affine, atol=0.001, rtol=1e-6),
            "Mask and MRI have different grids. Match shape and affine before importing.",
        )
        check(
            np.isfinite(labels).all()
            and labels.min() >= 0
            and labels.max() <= 255
            and np.all(labels == np.rint(labels)),
            "Use integer mask labels from 0 to 255.",
        )
        labels = labels.astype("u1")
    else:
        labels = None
    # Array axes in memory increase right, anterior, superior (RAS).
    orientation = nib.orientations.io_orientation(affine)
    transform = affine @ nib.orientations.inv_ornt_aff(orientation, vol.shape)
    vol = nib.orientations.apply_orientation(vol, orientation)
    if labels is not None:
        labels = nib.orientations.apply_orientation(labels, orientation)
    spacing = np.linalg.norm(transform[:3, :3], axis=0)
    oblique = not np.allclose(transform[:3, :3], np.diag(spacing), atol=1e-5)
    if oblique:
        corners = np.array(list(np.ndindex(2, 2, 2))) * (np.array(vol.shape) - 1)
        world = nib.affines.apply_affine(transform, corners)
        shape = tuple(np.ceil(np.ptp(world, axis=0) / spacing).astype(int) + 1)
        bounds(shape)
        target = np.diag([*spacing, 1.0])
        target[:3, 3] = world.min(axis=0)
        to_source = np.linalg.inv(transform) @ target
        vol = ndimage.affine_transform(
            vol, to_source, output_shape=shape, order=1, cval=float(vol.min())
        )
        if labels is not None:
            labels = ndimage.affine_transform(
                labels, to_source, output_shape=shape, order=0
            )
        transform = target
    return vol, labels, transform, oblique


def surface(a, spacing, fine=False):
    # Shared boundary vertices of exposed voxel faces. Smooth in physical units.
    box = ndimage.find_objects(a, max_label=1)[0]
    lo = np.array([r.start for r in box])
    hi = np.array([r.stop for r in box])
    stride = 1 if fine else max(1, int(np.ceil(max(hi - lo) / 220)))
    for _ in range(10):
        grid = a[tuple(slice(x, y, stride) for x, y in zip(lo, hi))]
        if not grid.any():
            raise ImageError("A segment is too sparse for a reduced-resolution model.")
        p = np.pad(grid.astype(np.int8), 1)
        sides = [np.diff(p, axis=i) for i in range(3)]
        if sum(np.count_nonzero(t) for t in sides) <= 105000:
            break
        check(
            not fine,
            "Coronary mask too large to preserve thin branches. Crop the scan and mask together.",
        )
        stride += 1
    else:
        raise ImageError("Surface too complex for this viewer. Crop the study first.")
    faces = []
    for axis, side in enumerate(sides):
        u, v = np.eye(3, dtype=int)[[(axis + 1) % 3, (axis + 2) % 3]]
        for sign in (1, -1):
            starts = np.argwhere(side == sign) - u - v
            offsets = [0 * u, u, u + v, v] if sign < 0 else [0 * u, v, u + v, u]
            faces.append(starts[:, None, :] + np.array(offsets)[None, :, :])
    shape = np.array(grid.shape) + 1
    raw = np.ravel_multi_index(np.concatenate(faces).transpose(2, 0, 1), shape)
    points, inv = np.unique(raw, return_inverse=True)
    quads = inv.reshape(-1, 4)
    triangles = quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3).astype("<u4")
    xyz = (
        np.stack(np.unravel_index(points, shape), 1) * stride + lo - stride / 2
    ) * spacing
    i, j = quads.ravel(), np.roll(quads, -1, axis=1).ravel()
    mat = sparse.csr_matrix((np.ones(len(i)), (i, j)), shape=(len(points),) * 2)
    mat = sparse.diags(1 / np.maximum(1, np.asarray(mat.sum(1)).ravel())) @ mat
    for alpha in [0.55, -0.52] * (3 if fine else 11):
        xyz += alpha * (mat @ xyz - xyz)
    a, b, c = xyz[triangles].transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    normal = np.zeros_like(xyz)
    for face in triangles.T:
        np.add.at(normal, face, n)
    for _ in range(4):
        normal = 0.35 * normal + 0.65 * (mat @ normal)
    normal /= np.maximum(1e-10, np.linalg.norm(normal, axis=1, keepdims=True))
    vertices = np.hstack((xyz, normal)).astype("<f4")
    return (
        struct.pack("<II", len(points), triangles.size)
        + vertices.tobytes()
        + triangles.tobytes()
    )


def build(vol, labels, affine, oblique, key, title, source, known):
    spacing = np.linalg.norm(affine[:3, :3], axis=0)
    lo, hi = map(float, np.percentile(vol[::2, ::2, ::2], [0.5, 99.7]))
    if hi <= lo:
        lo, hi = float(vol.min()), float(vol.max())
    check(hi > lo, "Constant volume has no visible intensity variation.")
    meta = dict(
        id=key,
        title=title,
        source=source,
        shape=list(vol.shape),
        affine=affine.tolist(),
        spacing=spacing.tolist(),
        resampled=oblique,
        window=[lo, hi],
        minimum=float(vol.min()),
        maximum=float(vol.max()),
        layers=[],
        known=known,
    )
    if labels is not None:
        ids = np.unique(labels)
        ids = ids[ids != 0]
        check(0 < len(ids) <= 16, "Supply a nonempty label map of up to 16 structures.")
        for k in ids:
            roi = labels == k
            meta["layers"].append(
                dict(
                    id=int(k),
                    name=NAMES[k] if known else f"Segment {k}",
                    center=np.round(ndimage.center_of_mass(roi)).astype(int).tolist(),
                    ml=round(float(roi.sum() * np.prod(spacing) / 1000), 2),
                )
            )
    meta["center"] = (
        np.round(ndimage.center_of_mass(labels > 0)).astype(int).tolist()
        if labels is not None
        else [n // 2 for n in vol.shape]
    )
    return meta, np.asfortranarray(vol, dtype="<f4"), labels


class Studies:
    def __init__(self, base):
        self.path = base / "studies"
        self.lock = threading.RLock()
        self.key = None
        self.data = None
        self.mesh = None

    def catalog(self):
        rows = [
            dict(
                id="hv" + str(i),
                title=f"HVSMR · {i:03}",
                source=(
                    "Severe DORV · VSD · superior–inferior ventricles · prior Glenn"
                    if i == 34
                    else "DORV + VSD · reference labels"
                ),
            )
            for i in SAMPLES
        ]
        for f in sorted(
            self.path.glob("*.npz"), key=lambda p: p.stat().st_mtime, reverse=True
        ):
            rows.append(
                dict(id=f.stem, title="Local · " + f.stem[:8], source="Imported MRI")
            )
        return rows

    def load(self, key):
        with self.lock:
            if self.key != key:
                if key in ["hv" + str(i) for i in SAMPLES]:

                    def read(suffix):
                        return nifti(
                            (
                                ROOT
                                / "samples"
                                / f"pat{key[2:]}_cropped{suffix}.nii.gz"
                            ).read_bytes()
                        )

                    data = build(
                        *canonical(*read(""), read("_seg")),
                        key,
                        f"HVSMR · {int(key[2:]):03}",
                        "HVSMR-2.0 · reference labels",
                        True,
                    )
                else:
                    f = self.path / (key + ".npz")
                    check(f.exists(), "Study unavailable.")
                    with np.load(f, allow_pickle=False) as saved:
                        mask = saved["labels"]
                        data = (
                            json.loads(str(saved["meta"])),
                            saved["vol"],
                            mask if mask.size else None,
                        )
                self.key, self.data, self.mesh = key, data, None
            return self.data

    def resource(self, key, kind):
        with self.lock:
            meta, vol, labels = self.load(key)
            if kind == "wall":
                check(meta["known"], "Wall preview unavailable.")
                return gzip.decompress(
                    (ROOT / "anatomy" / (key + ".wall.gz")).read_bytes()
                )
            if kind == "info":
                return meta
            if kind == "pixels":
                return vol.tobytes(order="F") + (
                    labels.tobytes(order="F") if labels is not None else b""
                )
            check(labels is not None, "This volume has no label map.")
            if self.mesh is None:
                cached = ROOT / "anatomy" / (key + ".mesh.gz")
                if meta["known"] and cached.is_file():
                    self.mesh = gzip.decompress(cached.read_bytes())
                    return self.mesh
                self.mesh = b"".join(
                    surface(
                        labels == layer["id"],
                        meta["spacing"],
                        fine=meta.get("cardiac") and layer["id"] == 10,
                    )
                    for layer in meta["layers"]
                )
            return self.mesh

    def ingest(self, data):
        # Length-prefixed images only. No filename or source tags enter the case store.
        with self.lock:
            check(len(data) > 4, "Empty upload.")
            count = struct.unpack_from("<I", data)[0]
            check(0 < count <= 32768 and count + 4 < len(data), "Malformed upload.")
            desc = json.loads(data[4 : 4 + count])
            cursor = 4 + count
            parts = []
            sizes = desc.get("sizes") if isinstance(desc, dict) else None
            check(
                isinstance(sizes, list) and 1 <= len(sizes) <= 1537,
                "Invalid file count.",
            )
            for size in sizes:
                check(
                    type(size) is int and 0 < size <= len(data) - cursor,
                    "Truncated upload.",
                )
                parts.append(data[cursor : cursor + size])
                cursor += size
            check(cursor == len(data), "Unexpected trailing bytes.")
            mask = nifti(parts.pop()) if desc.get("mask") else None
            if desc.get("format") == "nifti":
                check(len(parts) == 1, "Choose a single NIfTI scan.")
                scan = nifti(parts[0])
            else:
                scan = dicom(parts)
            key = uuid.uuid4().hex
            source = "NIfTI" if len(parts) == 1 else "DICOM"
            meta, vol, labels = build(
                *canonical(*scan, mask),
                key,
                "Local · " + key[:8],
                source + (" · supplied labels" if mask else " · image only"),
                False,
            )
            if desc.get("cardiac"):
                check(
                    mask is not None and labels.max() <= 10,
                    "Cardiac mode requires aligned labels with IDs 1–10.",
                )
                meta["cardiac"] = True
                names = NAMES + ["Myocardium", "Coronary arteries"]
                for layer in meta["layers"]:
                    layer["name"] = names[layer["id"]]
            self.path.mkdir(exist_ok=True, parents=True)
            tmp = self.path / (key + ".part")
            try:
                with tmp.open("wb") as handle:
                    np.savez(
                        handle,
                        meta=json.dumps(meta),
                        vol=vol,
                        labels=labels if mask else np.empty(0),
                    )
                tmp.replace(self.path / (key + ".npz"))
            finally:
                tmp.unlink(missing_ok=True)
            self.key, self.data, self.mesh = key, (meta, vol, labels), None
            return meta
