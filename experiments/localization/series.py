"""Optional local adapter for a single regular stack of classic MR slices."""

import numpy as np
import nibabel as nib
from pathlib import Path


def read_series(folder):
    import pydicom
    from pydicom.uid import MRImageStorage

    series = set()
    frames = set()
    payload = []
    for f in Path(folder).iterdir():
        if not f.is_file() or f.name.startswith("."):
            continue
        d = pydicom.dcmread(f)
        if (
            d.SOPClassUID != MRImageStorage
            or d.Modality != "MR"
            or int(d.get("NumberOfFrames", 1)) != 1
            or d.PhotometricInterpretation != "MONOCHROME2"
        ):
            raise ValueError("Only one classic grayscale MR volume is supported.")
        if d.file_meta.TransferSyntaxUID.is_compressed:
            raise ValueError(
                "Use uncompressed classic slices or convert to NIfTI first."
            )
        series.add((d.StudyInstanceUID, d.SeriesInstanceUID, d.FrameOfReferenceUID))
        frames.add(
            (
                str(d.get("EchoTime", "")),
                str(d.get("TemporalPositionIdentifier", "")),
                str(d.get("TriggerTime", "")),
            )
        )
        pos = np.asarray(d.ImagePositionPatient, float)
        orient = np.asarray(d.ImageOrientationPatient, float).reshape(2, 3)
        spacing = np.asarray(d.PixelSpacing, float)
        pixels = d.pixel_array.astype("f") * float(d.get("RescaleSlope", 1)) + float(
            d.get("RescaleIntercept", 0)
        )
        if not payload:
            base = orient
            pitch = spacing
            shape = pixels.shape
        if (
            not np.allclose(orient, base, atol=1e-5)
            or not np.allclose(spacing, pitch)
            or pixels.shape != shape
        ):
            raise ValueError("Inconsistent slice geometry.")
        payload.append((pos, pixels))
    if len(series) != 1 or len(frames) != 1 or len(payload) < 16:
        raise ValueError(
            "Expected a single MR series and phase with at least 16 slices."
        )
    if np.any(pitch <= 0) or not np.allclose(base @ base.T, np.eye(2), atol=1e-4):
        raise ValueError("Invalid pixel geometry.")
    normal = np.cross(*base)
    payload.sort(key=lambda pair: pair[0] @ normal)
    deltas = np.diff(np.stack([p for p, y in payload]), axis=0)
    step = np.mean(deltas, axis=0) @ normal
    if step < 0.01 or not np.allclose(deltas, step * normal, atol=0.01, rtol=0.001):
        raise ValueError("Duplicate, missing or irregular slices.")
    affine = np.eye(4)
    affine[:3, :3] = np.column_stack(
        [base[1] * pitch[0], base[0] * pitch[1], step * normal]
    )
    affine[:3, 3] = payload[0][0]
    n = nib.Nifti1Image(
        np.stack([p for _, p in payload], axis=-1), np.diag([-1, -1, 1, 1]) @ affine
    )
    n.header.set_xyzt_units("mm")
    return n
