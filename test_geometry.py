import unittest
import numpy as np
from example import build
from research.generator.base.surface import certify, sample, wall


class MeshTests(unittest.TestCase):
    def test_shared_seam(self):
        _, ((f1, s1, a), (f2, s2, b)) = build()
        np.testing.assert_array_equal(f1, f2)
        np.testing.assert_array_equal(s1, s2)
        np.testing.assert_array_equal(a[s1], 0)
        self.assertGreater(b.max(), a.max())

    def test_broken_seam_rejected(self):
        vertices, patches = build()
        faces, seam, z = patches[0]
        z[seam[0]] = 0.2
        with self.assertRaises(AssertionError):
            certify(vertices, faces, seam, z)

    def test_affine_interpolation(self):
        v, _ = wall(lambda x, y: 4 * x - 2 * y + 1)
        x, y = np.random.default_rng(92).uniform(0, 14, (2, 100))
        np.testing.assert_allclose(sample(v[:, 2], x, y), 4 * x - 2 * y + 1, atol=1e-11)
