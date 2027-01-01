"""Synthetic image orientation, ambiguity and input tests. No patient data."""

import tempfile, numpy as np, nibabel as nib
from pathlib import Path
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid, MRImageStorage
from scan import load_scan
from automatic import calculate, coarse


def test():
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        sub = folder / "study"
        sub.mkdir()
        x = np.arange(25 * 24 * 18, dtype="uint16").reshape(25, 24, 18)
        a = np.array(
            [[0, -0.7, 0, -10], [-1.2, 0, 0, 6], [0, 0, 1.4, -12], [0, 0, 0, 1]]
        )
        study, series, frame = [generate_uid() for _ in range(3)]
        for j in range(18):
            uid = generate_uid()
            meta = FileMetaDataset()
            meta.TransferSyntaxUID = ExplicitVRLittleEndian
            meta.MediaStorageSOPClassUID = MRImageStorage
            meta.MediaStorageSOPInstanceUID = uid
            d = FileDataset(None, {}, file_meta=meta, preamble=b"\x00" * 128)
            d.SOPClassUID = MRImageStorage
            d.SOPInstanceUID = uid
            d.SeriesInstanceUID = series
            d.StudyInstanceUID = study
            d.FrameOfReferenceUID = frame
            d.Modality = "MR"
            d.Rows, d.Columns = x.shape[:2]
            d.PixelSpacing = [1.2, 0.7]
            d.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
            d.ImagePositionPatient = [10, -6, round(1.4 * j - 12, 4)]
            d.SamplesPerPixel = 1
            d.PhotometricInterpretation = "MONOCHROME2"
            d.BitsAllocated = d.BitsStored = 16
            d.HighBit = 15
            d.PixelRepresentation = 0
            d.PixelData = x[:, :, j].tobytes()
            d.save_as(sub / f"{99-j}.dcm", enforce_file_format=True)
        img = nib.Nifti1Image(x, a)
        img.header.set_xyzt_units("mm")
        nib.save(img, folder / "image.nii.gz")
        nib.save(
            img.as_reoriented(np.array([[2, -1], [1, 1], [0, -1]])),
            folder / "other.nii.gz",
        )
        V, A = load_scan(folder / "image.nii.gz")
        for k in (sub, folder / "other.nii.gz"):
            W, B = load_scan(k)
            assert np.array_equal(V, W) and np.allclose(A, B, atol=1e-5)
            assert np.allclose(coarse(V), coarse(W))
        (sub / "90.dcm").unlink()
        try:
            load_scan(sub)
        except ValueError:
            pass
        else:
            raise AssertionError("Gap missed")
        assert (
            calculate(np.zeros((32, 32, 32)), np.eye(4), None)[0]["status"] == "review"
        )
        print(
            "DICOM geometry, flipped NIfTI, gap rejection and uniform-volume checks passed"
        )


if __name__ == "__main__":
    test()
