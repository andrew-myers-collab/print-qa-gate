import os
import struct
import tempfile
import unittest
import zipfile

from printgate import checks, formats, profiles, stl
from tests.helpers2 import (cube, jack, model_xml, mesh_xml, run, simple_3mf, write_3mf,
                            write_obj, RELS)
from printgate.samples import box

GENERAL = profiles.load()["general"]


def ids(rec):
    return {f["id"] for f in rec["findings"]}


def same(a, b):
    a, b = dict(a), dict(b)
    a.pop("file"), b.pop("file")
    return a == b


class TempCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.dir, *parts)

    def write_text(self, name, text):
        with open(self.path(name), "w", newline="\n") as fh:
            fh.write(text)
        return self.path(name)


class ObjTests(TempCase):
    def test_cube_matches_stl(self):
        stl.write_binary(self.path("c.stl"), cube())
        write_obj(self.path("c.obj"), cube())
        self.assertTrue(same(checks.check_file(self.path("c.stl"), GENERAL),
                             checks.check_file(self.path("c.obj"), GENERAL)))

    def test_quads_are_fanned(self):
        p = self.write_text("q.obj", "v 0 0 0\nv 10 0 0\nv 10 10 0\nv 0 10 0\nf 1 2 3 4\n")
        tris = formats.read_obj(p)
        self.assertEqual(len(tris), 2)
        self.assertEqual(tris[1], ((0.0, 0.0, 0.0), (10.0, 10.0, 0.0), (0.0, 10.0, 0.0)))

    def test_negative_indices(self):
        p = self.write_text("n.obj", "v 0 0 0\nv 10 0 0\nv 0 10 0\nf -3 -2 -1\n")
        self.assertEqual(formats.read_obj(p), [((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 10.0, 0.0))])

    def test_slash_forms(self):
        p = self.write_text("s.obj", "# note\nvn 0 0 1\nvt 0 0\nv 0 0 0\nv 1 0 0\nv 0 1 0\n"
                                     "f 1/1 2/1 3/1\nf 1//1 2//1 3//1\nf 1/1/1 2/1/1 3/1/1\nf 1 2 3\n")
        tris = formats.read_obj(p)
        self.assertEqual(len(tris), 4)
        self.assertEqual(len(set(tris)), 1)

    def test_bad_index_is_mesh001(self):
        for text in ("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 9\n", "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 0 1 2\n",
                     "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 x\n", "v 0 0 0\n", "f 1 2 3\n"):
            rec = checks.check_file(self.write_text("b.obj", text), GENERAL)
            self.assertEqual(ids(rec), {"MESH001"}, text)
            self.assertEqual(rec["result"], "FAIL")

    def test_folder_skips_obj_without_flag(self):
        stl.write_binary(self.path("a.stl"), cube())
        write_obj(self.path("b.obj"), cube())
        _, out, _ = run(["check", self.dir, "--profile", "general"])
        self.assertIn("a.stl", out)
        self.assertNotIn("b.obj", out)
        _, out, _ = run(["check", self.dir, "--profile", "general", "--all-formats"])
        self.assertIn("b.obj", out)
        self.assertTrue(out.rstrip().endswith("2 file(s): 2 PASS, 0 PASS WITH NOTES, 0 FAIL"))
        self.assertEqual(run(["check", self.path("b.obj"), "--profile", "general"])[0], 0)


class ThreeMfTests(TempCase):
    def test_two_object_build(self):
        res = ('<object id="1" type="model">%s</object><object id="2" type="model">%s</object>'
               % (mesh_xml(cube()), mesh_xml(box(30, 0, 0, 50, 20, 20))))
        write_3mf(self.path("m.3mf"), model_xml(res, '<item objectid="1"/><item objectid="2"/>'))
        rec = checks.check_file(self.path("m.3mf"), GENERAL)
        self.assertEqual(rec["triangles"], 24)
        self.assertEqual(rec["shells"], 2)
        self.assertEqual(rec["size"], [50.0, 20.0, 20.0])

    def test_transform_moves_bbox(self):
        simple_3mf(self.path("t.3mf"), cube(), transform="1 0 0 0 1 0 0 0 1 100 200 300")
        rec = checks.check_file(self.path("t.3mf"), GENERAL)
        self.assertEqual(rec["bbox"], [100.0, 200.0, 300.0, 120.0, 220.0, 320.0])
        self.assertEqual(rec["volume_mm3"], 8000.0)

    def test_mirror_keeps_faces_outward(self):
        simple_3mf(self.path("t.3mf"), cube(), transform="-1 0 0 0 1 0 0 0 1 0 0 0")
        rec = checks.check_file(self.path("t.3mf"), GENERAL)
        self.assertEqual(rec["volume_mm3"], 8000.0)
        self.assertNotIn("MESH006", ids(rec))

    def test_unit_inch(self):
        simple_3mf(self.path("i.3mf"), cube(10), unit="inch")
        rec = checks.check_file(self.path("i.3mf"), GENERAL)
        self.assertEqual(rec["size"], [254.0, 254.0, 254.0])
        simple_3mf(self.path("u.3mf"), cube(10), unit="micron")
        self.assertEqual(checks.check_file(self.path("u.3mf"), GENERAL)["size"], [0.01] * 3)

    def test_component_reference(self):
        res = ('<object id="1" type="model">%s</object>'
               '<object id="2" type="model"><components>'
               '<component objectid="1"/>'
               '<component objectid="1" transform="1 0 0 0 1 0 0 0 1 50 0 0"/>'
               '</components></object>' % mesh_xml(cube()))
        write_3mf(self.path("c.3mf"), model_xml(res, '<item objectid="2" transform="1 0 0 0 1 0 0 0 1 0 5 0"/>'))
        rec = checks.check_file(self.path("c.3mf"), GENERAL)
        self.assertEqual(rec["triangles"], 24)
        self.assertEqual(rec["bbox"], [0.0, 5.0, 0.0, 70.0, 25.0, 20.0])

    def test_missing_start_part(self):
        write_3mf(self.path("n.3mf"), model_xml("", ""), rels=None)
        self.assertEqual(ids(checks.check_file(self.path("n.3mf"), GENERAL)), {"MESH001"})
        write_3mf(self.path("n2.3mf"), model_xml("", ""), rels=RELS.replace("3dmodel", "thumbnail"))
        self.assertEqual(ids(checks.check_file(self.path("n2.3mf"), GENERAL)), {"MESH001"})
        with open(self.path("junk.3mf"), "wb") as fh:
            fh.write(b"not a zip")
        self.assertEqual(ids(checks.check_file(self.path("junk.3mf"), GENERAL)), {"MESH001"})

    def test_bad_index(self):
        bad = mesh_xml(cube()).replace('v3="2"', 'v3="999"', 1)
        write_3mf(self.path("b.3mf"), model_xml('<object id="1" type="model">%s</object>' % bad,
                                                '<item objectid="1"/>'))
        rec = checks.check_file(self.path("b.3mf"), GENERAL)
        self.assertEqual(ids(rec), {"MESH001"})
        self.assertIn("out of range", rec["findings"][0]["data"])

    def test_oversize_entry_refused(self):
        simple_3mf(self.path("big.3mf"), cube())
        with open(self.path("big.3mf"), "rb") as fh:
            data = bytearray(fh.read())
        start = data.index(b"PK\x01\x02")
        struct.pack_into("<I", data, start + 24, 201 * 1024 * 1024)  # fake size in the central directory
        with open(self.path("big.3mf"), "wb") as fh:
            fh.write(data)
        self.assertEqual(zipfile.ZipFile(self.path("big.3mf")).infolist()[0].file_size, 201 * 1024 * 1024)
        rec = checks.check_file(self.path("big.3mf"), GENERAL)
        self.assertEqual(ids(rec), {"MESH001"})
        self.assertIn("200 MB", rec["findings"][0]["data"])

    def test_real_size_over_limit_refused(self):
        simple_3mf(self.path("s.3mf"), cube())
        old = formats.MAX_ENTRY
        formats.MAX_ENTRY = 100
        try:
            self.assertEqual(ids(checks.check_file(self.path("s.3mf"), GENERAL)), {"MESH001"})
        finally:
            formats.MAX_ENTRY = old

    def test_folder_flag(self):
        simple_3mf(self.path("a.3mf"), cube())
        self.assertEqual(run(["check", self.dir, "--profile", "general"])[0], 2)  # no STL in folder
        code, out, _ = run(["check", self.dir, "--profile", "general", "--all-formats"])
        self.assertEqual(code, 0)
        self.assertIn("a.3mf", out)


class RecursiveTests(TempCase):
    def heads(self, out):
        return [line.split(": ")[0] for line in out.splitlines()
                if line.endswith((": PASS", ": FAIL", ": PASS WITH NOTES")) and not line.startswith(" ")]

    def test_nested_files_in_order(self):
        for rel in ("b.stl", "sub/a.stl", "sub/deep/c.stl", "a.stl"):
            os.makedirs(os.path.dirname(self.path(rel)), exist_ok=True)
            stl.write_binary(self.path(rel), cube())
        code, out, _ = run(["check", self.dir, "--profile", "general", "--recursive"])
        got = [os.path.relpath(h, self.dir).replace(os.sep, "/") for h in self.heads(out)]
        self.assertEqual(got, ["a.stl", "b.stl", "sub/a.stl", "sub/deep/c.stl"])

    def test_top_level_without_flag(self):
        os.makedirs(self.path("sub"))
        stl.write_binary(self.path("a.stl"), cube())
        stl.write_binary(self.path("sub", "b.stl"), cube())
        _, out, _ = run(["check", self.dir, "--profile", "general"])
        self.assertEqual(len(self.heads(out)), 1)

    def test_link_loop_does_not_hang(self):
        os.makedirs(self.path("sub"))
        stl.write_binary(self.path("sub", "a.stl"), cube())
        try:
            os.symlink(self.dir, self.path("sub", "loop"), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this system cannot make symbolic links")
        code, out, _ = run(["check", self.dir, "--profile", "general", "--recursive"])
        self.assertEqual(len(self.heads(out)), 1)

    @unittest.skipUnless(os.name == "nt", "junctions exist only on Windows")
    def test_junction_loop_does_not_hang(self):
        import subprocess
        os.makedirs(self.path("sub"))
        stl.write_binary(self.path("sub", "a.stl"), cube())
        made = subprocess.run(["cmd", "/c", "mklink", "/J", self.path("sub", "loop"), self.dir],
                              capture_output=True)
        if made.returncode:
            self.skipTest("cannot make a junction")
        code, out, _ = run(["check", self.dir, "--profile", "general", "--recursive"])
        self.assertEqual(len(self.heads(out)), 1)


if __name__ == "__main__":
    unittest.main()
