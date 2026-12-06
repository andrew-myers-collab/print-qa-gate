import json
import os
import re
import tempfile
import unittest

from printgate import checks, overhang, profiles, mesh
from printgate.messages import OPTIONAL_MESSAGES
from tests.helpers2 import cube, jack, run, t_shape
from printgate import stl

GENERAL = profiles.load()["general"]
WITH_FIELD = dict(GENERAL, max_overhang_share=0.1)


def ids(rec):
    return {f["id"] for f in rec["findings"]}


def shares_of(tris):
    verts, faces = mesh.weld(tris)
    return overhang.shares(verts, faces)


class OverhangTests(unittest.TestCase):
    def test_cube_has_zero_share(self):
        self.assertEqual(set(shares_of(cube()).values()), {0.0})

    def test_t_shape_per_direction(self):
        s = shares_of(t_shape())
        self.assertGreater(s["+Z"], 0)
        self.assertGreater(s["+X"], 0)
        self.assertGreater(s["-X"], 0)
        self.assertEqual(s["-Z"], 0)  # bar down, stem up: nothing hangs
        # the lowest share is 0, so the T prints without supports and does not fire
        self.assertNotIn("OVER001", ids(checks.check_triangles("t", t_shape(), WITH_FIELD)))

    def test_crossing_bars_hang_in_every_direction(self):
        s = shares_of(jack())
        self.assertTrue(all(v > 0 for v in s.values()), s)
        rec = checks.check_triangles("j", jack(), WITH_FIELD)
        self.assertIn("OVER001", ids(rec))
        self.assertEqual(rec["result"], "PASS WITH NOTES")
        self.assertEqual(rec["overhang_share"], round(min(s.values()), 4))

    def test_no_field_no_check(self):
        rec = checks.check_triangles("j", jack(), GENERAL)
        self.assertNotIn("OVER001", ids(rec))
        self.assertNotIn("overhang_share", rec)
        for prof in profiles.load().values():
            self.assertNotIn("max_overhang_share", prof)

    def test_text_is_short_and_plain(self):
        jargon = ("manifold", "normal", "vertex", "vertices", "mesh", "tetrahed", "bbox", "winding")
        self.assertIn("OVER001", OPTIONAL_MESSAGES)
        self.assertEqual(OPTIONAL_MESSAGES["OVER001"][1], "Parts of the model hang in the air.")
        for cid, (_, title, meaning, action) in OPTIONAL_MESSAGES.items():
            for text in (title, meaning, action):
                for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
                    self.assertLessEqual(len(sentence.split()), 20, (cid, sentence))
                for word in jargon:
                    self.assertNotIn(word, text.lower())

    def test_json_key_only_with_field(self):
        with tempfile.TemporaryDirectory() as d:
            stl.write_binary(os.path.join(d, "j.stl"), jack())
            plain = json.loads(run(["check", d, "--profile", "general", "--format", "json"])[1])
            self.assertNotIn("overhang_share", plain["files"][0])
            pf = os.path.join(d, "p.json")
            with open(pf, "w") as fh:
                json.dump({"profiles": [dict(max_size=[200, 200, 200], min_size=[5, 5, 0.5],
                                             min_wall=1.2, warn_wall=1.6, max_shells=50,
                                             name="x", description="x", max_overhang_share=0.05)]}, fh)
            code, out, _ = run(["check", d, "--profile", "x", "--profiles", pf, "--format", "json"])
            data = json.loads(out)
            self.assertIn("overhang_share", data["files"][0])
            self.assertEqual([f["id"] for f in data["files"][0]["findings"]], ["OVER001"])
            self.assertEqual(code, 0)

    def test_bad_field_value_is_pro002(self):
        for bad in (-0.1, 1.5, "x", True):
            with self.assertRaises(profiles.ProfileError) as ctx:
                profiles.validate(dict(GENERAL, max_overhang_share=bad))
            self.assertEqual(ctx.exception.code, "PRO002")
        self.assertEqual(profiles.validate(dict(GENERAL, max_overhang_share=0))["max_overhang_share"], 0.0)


if __name__ == "__main__":
    unittest.main()
