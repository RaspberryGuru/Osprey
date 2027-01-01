"""Unit checks without a GPU. The launcher performs the integration checks."""

import unittest
from types import SimpleNamespace
from native import F, I, np, csr
from engine import topology, metrics
from pcg import layout
from tiles import parts, changed, Grid, rotation
from benchmark import project, SAMPLES


class TestTopology(unittest.TestCase):
    def test_pair_and_boundary(self):
        m = SimpleNamespace(
            n=2,
            nf=3,
            ni=1,
            owner=np.array([0, 0, 1], I),
            neighbour=np.array([1], I),
            patch=np.array([0, 2, 4], I),
            face=np.arange(36, dtype=F),
            cell=np.arange(10, dtype=F),
        )
        a = topology(m)
        np.testing.assert_array_equal(a["off"], [0, 2, 4])
        np.testing.assert_array_equal(
            a["edge"], [[1, 0, 0, 0], [2, 1, 0, 2], [3, 2, 0, 4], [0, 0, 1, 0]]
        )
        z = metrics(SimpleNamespace(m=m, src=np.ones(6, F)))
        np.testing.assert_array_equal(z["face"][:, 7], [7, 0, 0])
        np.testing.assert_array_equal(z["face"][:, 3], [3, 15, 27])
        np.testing.assert_array_equal(z["src"][:, 0], [3, 8])
        self.assertEqual(m.face[19], 19)

    def test_galerkin(self):
        f = SimpleNamespace(
            n=4,
            owner=np.array([0, 0, 1, 2], I),
            col=np.array([1, 2, 3, 3], I),
            group=np.array([0, 0, 1, 1], I),
            edges=np.array([-1, 0, 0, -1], I),
        )
        c = SimpleNamespace(n=2, w=[1])
        row, col, index, group, ranges, child, sums, perm = layout((f, c))
        np.testing.assert_array_equal(row, [0, 2, 4, 6, 8])
        np.testing.assert_array_equal(np.bincount(index), [2] * 4)
        np.testing.assert_array_equal(group[child], [0, 0, 1, 1])
        np.testing.assert_array_equal(sums, [0, 2])
        np.testing.assert_array_equal(perm, [1, 2])
        np.testing.assert_array_equal(ranges, [0, 2, 4])

    def test_isolated_csr_rows(self):
        rows, ids = csr(np.array([2, 0, 2], I), 4)
        np.testing.assert_array_equal(rows, [0, 1, 1, 3, 3])
        np.testing.assert_array_equal(ids, [1, 0, 2])


class TestGeometry(unittest.TestCase):
    def test_rotation(self):
        a = rotation(0.4, -0.2, 0.6)
        np.testing.assert_allclose(a.T @ a, np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(a), 1.0)

    def test_invalidation(self):
        p, r = parts({})
        grid = Grid(8)
        self.assertFalse(changed(p, p, r, r))
        q, s = parts(dict(camera=38))
        self.assertTrue(grid.mask(changed(p, q, r, s)).any())
        np.testing.assert_array_equal(grid.mask(changed(p, q, r, s)), grid.mask(changed(q, p, s, r)))
        t = r.copy()
        t[0, 1] += 1
        self.assertTrue(changed(p, p, r, t))


class TestModel(unittest.TestCase):
    def test_quick(self):
        rows = [dict(step=s, wall=2) for s in SAMPLES]
        rows[0]["wall"] = 4
        m = project(rows, 3, 192)
        self.assertAlmostEqual(m["seconds"], 645)
        self.assertAlmostEqual(m["serial_compute_minutes"], 2064)
        self.assertFalse(m["measured"])
        with self.assertRaises(ValueError):
            project(rows[:-1], 3, 192)

    def test_continuous(self):
        m = project([dict(step=s, wall=0.25) for s in range(1, 321)], 2, 192)
        self.assertEqual(m["seconds"], 82)
        self.assertTrue(m["measured"])


if __name__ == "__main__":
    unittest.main()
