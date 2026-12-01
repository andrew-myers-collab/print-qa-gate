import math
import unittest

from printgate import checks, mesh, profiles, wall
from printgate.samples import box, tube

PROFS = profiles.load()
GRIP = PROFS["utensil-grip"]


def ids(rec):
    return {f["id"] for f in rec["findings"]}


def profile(**kw):
    base = dict(GRIP)
    base.update(kw)
    return base


class SizeTests(unittest.TestCase):
    def test_sorted_compare(self):
        # 100 x 30 x 30 sorted is within max 160/60/60 and min 40/15/15
        rec = checks.check_triangles("x", box(0, 0, 0, 30, 100, 30), profile(warn_wall=2.4))
        self.assertEqual(rec["result"], "PASS")

    def test_rotated_part_passes(self):
        for dims in [(150, 50, 20), (20, 150, 50), (50, 20, 150)]:
            p = profile(min_size=[40.0, 15.0, 15.0])
            rec = checks.check_triangles("x", box(0, 0, 0, *dims), p)
            self.assertNotIn("SIZE001", ids(rec), dims)
            self.assertNotIn("SIZE002", ids(rec), dims)

    def test_too_small(self):
        rec = checks.check_triangles("x", box(0, 0, 0, 30, 30, 30), GRIP)
        self.assertIn("SIZE002", ids(rec))
        self.assertEqual(rec["result"], "FAIL")

    def test_bed_fit(self):
        big = box(0, 0, 0, 190, 180, 20)
        gen = PROFS["general"]
        self.assertNotIn("SIZE003", ids(checks.check_triangles("x", big, gen, (200, 200, 200))))
        # 190 x 180 fits a 180 x 200 bed when turned 90 degrees
        self.assertNotIn("SIZE003", ids(checks.check_triangles("x", big, gen, (180, 200, 50))))
        self.assertIn("SIZE003", ids(checks.check_triangles("x", big, gen, (185, 185, 185))))

    def test_inch_detection(self):
        small = box(0, 0, 0, 100 / 25.4, 30 / 25.4, 30 / 25.4)
        self.assertIn("UNIT001", ids(checks.check_triangles("x", small, GRIP)))
        # 30 mm cube: 30 * 25.4 does not fit max 160, so no inch warning
        self.assertNotIn("UNIT001", ids(checks.check_triangles("x", box(0, 0, 0, 30, 30, 30), GRIP)))


class WallTests(unittest.TestCase):
    TRI = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0))

    def test_ray_hit(self):
        t = wall.ray_triangle((0.2, 0.2, 1.0), (0.0, 0.0, -1.0), *self.TRI)
        self.assertAlmostEqual(t, 1.0)
        # back side counts too
        t = wall.ray_triangle((0.2, 0.2, -2.0), (0.0, 0.0, 1.0), *self.TRI)
        self.assertAlmostEqual(t, 2.0)

    def test_ray_miss(self):
        self.assertIsNone(wall.ray_triangle((2.0, 2.0, 1.0), (0.0, 0.0, -1.0), *self.TRI))
        self.assertIsNone(wall.ray_triangle((0.2, 0.2, 1.0), (0.0, 0.0, 1.0), *self.TRI))

    def test_ray_parallel(self):
        self.assertIsNone(wall.ray_triangle((0.2, 0.2, 0.0), (1.0, 0.0, 0.0), *self.TRI))

    def test_tube_wall(self):
        m = mesh.analyze(tube(30, 20, 100))
        thick, face = wall.min_wall(m["verts"], m["faces"], 6.0, 2000)
        self.assertIsNotNone(face)
        self.assertLess(abs(thick - 5.0), 0.05)

    def test_thin_tube(self):
        rec = checks.check_triangles("x", tube(30, 28.4, 100), GRIP)
        self.assertEqual(ids(rec), {"WALL001"})
        self.assertLess(abs(rec["min_wall_mm"] - 0.8), 0.05)

    def test_grid_equals_brute_force(self):
        m = mesh.analyze(tube(12, 8, 10, segments=12) + box(20, 0, 0, 23, 5, 5))
        verts, faces = m["verts"], m["faces"]
        limit = 5.0
        grid = wall.Grid(verts, faces, limit)
        for fi in range(len(faces)):
            orig, d = wall.sample_ray(verts, faces[fi])
            end = tuple(orig[k] + limit * d[k] for k in range(3))
            fast = wall.nearest_hit(orig, d, verts, faces, grid.candidates(orig, end), limit)
            slow = wall.nearest_hit(orig, d, verts, faces, range(len(faces)), limit)
            if slow is None:
                self.assertIsNone(fast)
            else:
                self.assertAlmostEqual(fast, slow, places=9)

    def test_skip_when_open(self):
        rec = checks.check_triangles("x", tube(30, 28.4, 100)[:-1], GRIP)
        self.assertEqual(ids(rec), {"MESH002"})
        self.assertIsNone(rec["min_wall_mm"])

    def test_stride_sampling(self):
        tris = tube(30, 28.4, 100)
        m = mesh.analyze(tris)
        n = len(m["faces"])
        thick, face = wall.min_wall(m["verts"], m["faces"], 2.4, 10)
        self.assertEqual(face % math.ceil(n / 10), 0)


if __name__ == "__main__":
    unittest.main()
