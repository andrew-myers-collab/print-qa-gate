import os
import struct
import tempfile
import unittest

from printgate import checks, mesh, profiles, stl
from printgate.samples import box, flip, tube

GENERAL = profiles.load()["general"]


def ids(rec):
    return {f["id"] for f in rec["findings"]}


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, name):
        return os.path.join(self.dir, name)

    def test_binary(self):
        tris = box(0, 0, 0, 10, 20, 30)
        stl.write_binary(self.path("b.stl"), tris)
        self.assertEqual(os.path.getsize(self.path("b.stl")), 84 + 50 * 12)
        got = stl.read_stl(self.path("b.stl"))
        self.assertEqual(len(got), 12)
        self.assertEqual(tuple(got[0][1]), tuple(float(x) for x in tris[0][1]))

    def test_ascii(self):
        stl.write_ascii(self.path("a.stl"), box(0, 0, 0, 1, 2, 3))
        got = stl.read_stl(self.path("a.stl"))
        self.assertEqual(len(got), 12)
        self.assertEqual(got[0][0], (0.0, 0.0, 0.0))

    def test_ascii_crlf(self):
        stl.write_ascii(self.path("a.stl"), box(0, 0, 0, 1, 2, 3))
        with open(self.path("a.stl"), "rb") as fh:
            data = fh.read().replace(b"\n", b"\r\n")
        self.assertEqual(len(stl.parse_stl(data)), 12)

    def test_empty_file(self):
        open(self.path("e.stl"), "wb").close()
        rec = checks.check_file(self.path("e.stl"), GENERAL)
        self.assertEqual(ids(rec), {"MESH001"})
        self.assertEqual(rec["result"], "FAIL")

    def test_truncated_binary(self):
        stl.write_binary(self.path("t.stl"), box(0, 0, 0, 10, 10, 10))
        with open(self.path("t.stl"), "rb") as fh:
            data = fh.read()
        with open(self.path("t.stl"), "wb") as fh:
            fh.write(data[:-30])
        rec = checks.check_file(self.path("t.stl"), GENERAL)
        self.assertEqual(ids(rec), {"MESH001"})


class MeshTests(unittest.TestCase):
    def test_open_edges(self):
        m = mesh.analyze(box(0, 0, 0, 10, 10, 10)[:-1])
        self.assertEqual(m["open_edges"], 3)
        rec = checks.check_triangles("x", box(0, 0, 0, 10, 10, 10)[:-1], GENERAL)
        self.assertIn("MESH002", ids(rec))
        self.assertIn("3", next(f["data"] for f in rec["findings"] if f["id"] == "MESH002"))

    def test_non_manifold(self):
        a, b, c = (0, 0, 10), (10, 0, 10), (5, 5, 15)
        m = mesh.analyze(box(0, 0, 0, 10, 10, 10) + [(a, b, c), (a, c, b)])
        self.assertEqual(m["nonmanifold_edges"], 1)
        self.assertEqual(m["open_edges"], 0)

    def test_orientation_conflict(self):
        tris = box(0, 0, 0, 10, 10, 10)
        tris = tris[:2] + flip(tris[2:4]) + tris[4:]  # flip one side of the box
        m = mesh.analyze(tris)
        self.assertGreater(m["conflict_edges"], 0)
        self.assertIn("MESH004", ids(checks.check_triangles("x", tris, GENERAL)))

    def test_inside_out(self):
        rec = checks.check_triangles("x", flip(box(0, 0, 0, 10, 10, 10)), GENERAL)
        self.assertEqual(ids(rec), {"MESH006"})
        self.assertAlmostEqual(rec["volume_mm3"], -1000.0, places=3)

    def test_degenerate(self):
        tris = box(0, 0, 0, 10, 10, 10) + [((0, 0, 0), (0, 0, 0), (10, 0, 0))]
        rec = checks.check_triangles("x", tris, GENERAL)
        self.assertEqual(ids(rec), {"MESH005"})
        self.assertEqual(rec["result"], "PASS WITH NOTES")

    def test_weld(self):
        tris = box(0, 0, 0, 10, 10, 10)
        jitter = [tuple(tuple(c + 2e-7 for c in p) if k % 2 else p for k, p in enumerate(t)) for t in tris]
        verts, faces = mesh.weld(jitter)
        self.assertEqual(len(verts), 8)
        self.assertEqual(mesh.analyze(jitter)["open_edges"], 0)
        verts, _ = mesh.weld([((0, 0, 0), (1e-4, 0, 0), (0, 1, 0))])
        self.assertEqual(len(verts), 3)  # 1e-4 mm apart stays apart

    def test_shells(self):
        two = box(0, 0, 0, 10, 10, 10) + box(20, 0, 0, 30, 10, 10)
        self.assertEqual(mesh.analyze(two)["shells"], 2)
        self.assertEqual(mesh.analyze(box(0, 0, 0, 10, 10, 10))["shells"], 1)

    def test_volume(self):
        self.assertAlmostEqual(mesh.analyze(box(0, 0, 0, 10, 20, 30))["volume"], 6000.0, places=6)
        import math
        m = mesh.analyze(tube(30, 20, 100))
        expected = 0.5 * 48 * math.sin(2 * math.pi / 48) * (15 ** 2 - 10 ** 2) * 100
        self.assertAlmostEqual(m["volume"], expected, places=3)
        self.assertEqual((m["open_edges"], m["nonmanifold_edges"], m["conflict_edges"]), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
