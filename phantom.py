"""Generate an entirely synthetic NIfTI-1 test volume and two label regions."""

from pathlib import Path
import struct
import numpy as np


def write(path, values):
    header = bytearray(352)
    struct.pack_into("<i", header, 0, 348)
    struct.pack_into("<8h", header, 40, 3, *values.shape, 1, 1, 1, 1)
    struct.pack_into("<2h", header, 70, 2, 8)
    struct.pack_into("<8f", header, 76, *([1.0] * 8))
    struct.pack_into("<2f", header, 108, 352.0, 1.0)
    header[123] = 2
    struct.pack_into("<h", header, 254, 1)
    for axis in range(3):
        struct.pack_into("<f", header, 280 + 16 * axis + 4 * axis, 1.0)
    header[344:348] = b"n+1\0"
    path.write_bytes(header + values.astype("uint8").tobytes(order="F"))


if __name__ == "__main__":
    folder = Path(__file__).with_name("data")
    folder.mkdir(exist_ok=True)
    x, y, z = np.indices((96, 96, 96)) - 48
    a = ((x - 17) / 15) ** 2 + (y / 22) ** 2 + (z / 30) ** 2
    b = ((x + 17) / 14) ** 2 + (y / 23) ** 2 + (z / 27) ** 2
    mask = (a < 1).astype(int) + 2 * (b < 1)
    image = 12 + 80 * np.exp(-a) + 130 * np.exp(-b) + 40 * (mask > 0)
    write(folder / "phantom.nii", image)
    write(folder / "labels.nii", mask)
