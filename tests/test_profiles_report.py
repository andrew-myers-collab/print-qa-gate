import json
import re
import unittest

from printgate import checks, profiles, report
from printgate.messages import MESSAGES, finding
from printgate.samples import box, tube

GOOD = {"name": "t", "description": "test", "max_size": [160, 60, 60], "min_size": [40, 15, 15],
        "min_wall": 2.0, "warn_wall": 2.4, "max_shells": 1}


def bad(**kw):
    p = dict(GOOD)
    for k, v in kw.items():
        if v is None:
            del p[k]
        else:
            p[k] = v
    return p


class ProfileTests(unittest.TestCase):
    def test_builtin_valid(self):
        profs = profiles.load()
        self.assertEqual(set(profs), {"utensil-grip", "key-turner", "braille-label",
                                      "wheelchair-clamp", "general"})
        self.assertEqual(profs["braille-label"]["max_size"], [200.0, 60.0, 8.0])
        self.assertEqual(profs["general"]["wall_samples"], 2000)

    def assertCode(self, prof, code):
        with self.assertRaises(profiles.ProfileError) as ctx:
            profiles.validate(prof)
        self.assertEqual(ctx.exception.code, code)

    def test_pro001_missing(self):
        self.assertCode(bad(min_wall=None), "PRO001")
        self.assertCode(bad(description=None), "PRO001")

    def test_pro002_type(self):
        self.assertCode(bad(min_wall="2"), "PRO002")
        self.assertCode(bad(max_size=[160, 60]), "PRO002")
        self.assertCode(bad(max_shells=1.5), "PRO002")
        self.assertCode(bad(min_wall=0), "PRO002")
        self.assertCode(bad(max_shells=True), "PRO002")

    def test_pro003_min_over_max(self):
        self.assertCode(bad(min_size=[15, 65, 70]), "PRO003")  # sorted 70, 65, 15: 65 > 60
        self.assertCode(bad(min_size=[170, 15, 15]), "PRO003")

    def test_pro004_warn_below_min(self):
        self.assertCode(bad(warn_wall=1.5), "PRO004")


def sample_records():
    grip = profiles.load()["utensil-grip"]
    return [checks.check_triangles("ok.stl", tube(30, 20, 100), grip),
            checks.check_triangles("thin.stl", tube(30, 28.4, 100), grip),
            checks.check_triangles("cube.stl", box(0, 0, 0, 20, 20, 20), grip)]


class ReportTests(unittest.TestCase):
    def test_text_block_shape(self):
        text = report.to_text(sample_records())
        lines = text.splitlines()
        i = lines.index("thin.stl: FAIL")
        self.assertRegex(lines[i + 1], r"^  \[WALL001 error\] Walls are too thin\.$")
        self.assertTrue(lines[i + 2].startswith("  What it means: "))
        self.assertTrue(lines[i + 3].startswith("  What to do: "))
        self.assertTrue(lines[i + 4].startswith("  Data: min wall 0.80 mm at face "))
        self.assertEqual(lines[-1], "3 file(s): 1 PASS, 0 PASS WITH NOTES, 2 FAIL")

    def test_json_keys(self):
        data = json.loads(report.to_json(sample_records()))
        file_keys = {"file", "result", "triangles", "bbox", "size", "volume_mm3", "shells",
                     "min_wall_mm", "findings"}
        for rec in data["files"]:
            self.assertEqual(set(rec), file_keys)
            for f in rec["findings"]:
                self.assertEqual(set(f), {"id", "severity", "title", "meaning", "action", "data"})
        self.assertEqual(data["summary"], {"pass": 1, "notes": 0, "fail": 2})
        self.assertEqual(len(data["files"][0]["bbox"]), 6)

    def test_html_badges(self):
        page = report.to_html(sample_records(), "utensil-grip")
        self.assertEqual(len(re.findall(r'class="badge ', page)), 3)
        self.assertNotIn("<script", page.lower())
        self.assertIn('class="badge pass">PASS<', page)
        self.assertIn("not a medical device", page)

    def test_every_id_has_text(self):
        expected = {"MESH001", "MESH002", "MESH003", "MESH004", "MESH005", "MESH006", "SIZE001",
                    "SIZE002", "SIZE003", "UNIT001", "WALL001", "WALL002", "SHELL001",
                    "PRO001", "PRO002", "PRO003", "PRO004"}
        self.assertEqual(set(MESSAGES), expected)
        for cid, (sev, title, meaning, action) in MESSAGES.items():
            self.assertIn(sev, ("error", "warning", "usage"))
            for text in (title, meaning, action):
                self.assertTrue(text.strip(), cid)
        self.assertEqual(MESSAGES["WALL001"][1], "Walls are too thin.")

    def test_result_rule(self):
        warn, err = finding("WALL002", "x"), finding("WALL001", "x")
        self.assertEqual(checks.decide([]), "PASS")
        self.assertEqual(checks.decide([warn]), "PASS WITH NOTES")
        self.assertEqual(checks.decide([warn, err]), "FAIL")

    def test_sentences_short_and_plain(self):
        jargon = ("manifold", "normal", "vertex", "vertices", "mesh", "tetrahed", "bbox", "winding")
        for cid, (_, title, meaning, action) in MESSAGES.items():
            for text in (title, meaning, action):
                for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
                    self.assertLessEqual(len(sentence.split()), 20, (cid, sentence))
                low = text.lower()
                for word in jargon:
                    self.assertNotIn(word, low, (cid, word))


if __name__ == "__main__":
    unittest.main()
