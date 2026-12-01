import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

from printgate import checks, cli, profiles, samples

# Expected check IDs per sample under the utensil-grip profile.
# grip_inches also gets WALL001: its walls are 5 / 25.4 = 0.2 mm.
EXPECTED = {
    "ascii_cube.stl": set(["SIZE002"]),
    "fin.stl": {"MESH003", "MESH004", "SIZE002"},
    "grip_flipped.stl": {"MESH006"},
    "grip_huge.stl": {"SIZE001", "SIZE003"},
    "grip_inches.stl": {"SIZE002", "UNIT001", "WALL001"},
    "grip_notes.stl": {"WALL002"},
    "grip_ok.stl": set(),
    "grip_open.stl": {"MESH002"},
    "grip_thin.stl": {"WALL001"},
    "two_parts.stl": {"SHELL001"},
}
RESULTS = {"grip_ok.stl": "PASS", "grip_notes.stl": "PASS WITH NOTES",
           "two_parts.stl": "PASS WITH NOTES"}


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:  # argparse usage errors
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class SampleCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.paths = samples.generate(cls.tmp)
        cls.profs = profiles.load()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def test_expected_ids_all_samples(self):
        grip = self.profs["utensil-grip"]
        self.assertEqual(sorted(os.path.basename(p) for p in self.paths), sorted(EXPECTED))
        seen = set()
        for path in self.paths:
            name = os.path.basename(path)
            rec = checks.check_file(path, grip)
            got = {f["id"] for f in rec["findings"]}
            self.assertEqual(got, EXPECTED[name], name)
            self.assertEqual(rec["result"], RESULTS.get(name, "FAIL"), name)
            seen |= got
        # every check ID except MESH001, MESH005 and the PRO rules shows up at least once
        self.assertEqual(seen, {"MESH002", "MESH003", "MESH004", "MESH006", "SIZE001", "SIZE002",
                                "SIZE003", "UNIT001", "WALL001", "WALL002", "SHELL001"})
        cube = checks.check_file(os.path.join(self.tmp, "ascii_cube.stl"), self.profs["general"])
        self.assertEqual(cube["result"], "PASS")
        with open(os.path.join(self.tmp, "ascii_cube.stl"), "rb") as fh:
            self.assertTrue(fh.read(5) == b"solid")

    def test_exit_codes(self):
        ok = os.path.join(self.tmp, "grip_ok.stl")
        notes = os.path.join(self.tmp, "grip_notes.stl")
        self.assertEqual(run(["check", ok, notes, "--profile", "utensil-grip"])[0], 0)
        self.assertEqual(run(["check", self.tmp, "--profile", "utensil-grip"])[0], 1)
        self.assertEqual(run(["check", ok, "--profile", "no-such"])[0], 2)
        self.assertEqual(run(["check", ok, "--profile", "general", "--bed", "big"])[0], 2)
        self.assertEqual(run(["check", ok])[0], 2)
        self.assertEqual(run(["check", os.path.join(self.tmp, "missing.stl"), "--profile", "general"])[0], 2)
        badfile = os.path.join(self.tmp, "bad_profiles.json")
        with open(badfile, "w") as fh:
            json.dump([{"name": "x"}], fh)
        code, _, err = run(["check", ok, "--profile", "x", "--profiles", badfile])
        self.assertEqual(code, 2)
        self.assertIn("PRO001", err)
        code, out, _ = run(["profiles"])
        self.assertEqual(code, 0)
        self.assertIn("utensil-grip", out)

    def test_folder_order(self):
        code, out, _ = run(["check", self.tmp, "--profile", "utensil-grip"])
        heads = [line.split(": ")[0] for line in out.splitlines()
                 if line.endswith((": PASS", ": FAIL", ": PASS WITH NOTES")) and not line.startswith(" ")]
        self.assertEqual([os.path.basename(h) for h in heads], sorted(EXPECTED))
        self.assertTrue(out.rstrip().endswith("10 file(s): 1 PASS, 2 PASS WITH NOTES, 7 FAIL"))

    def test_json_and_html_output(self):
        out_json = os.path.join(self.tmp, "out", "r.json")
        out_html = os.path.join(self.tmp, "out", "r.html")
        self.assertEqual(run(["check", self.tmp, "--profile", "utensil-grip", "--format", "json",
                              "-o", out_json])[0], 1)
        with open(out_json, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["summary"], {"pass": 1, "notes": 2, "fail": 7})
        run(["check", self.tmp, "--profile", "utensil-grip", "--format", "html", "-o", out_html])
        with open(out_html, encoding="utf-8") as fh:
            self.assertEqual(fh.read().count('class="badge '), 10)

    def test_demo(self):
        cwd = os.getcwd()
        work = tempfile.mkdtemp()
        try:
            os.chdir(work)
            code, out, _ = run(["demo"])
        finally:
            os.chdir(cwd)
            shutil.rmtree(work)
        self.assertEqual(code, 0)
        self.assertEqual(out.rstrip().splitlines()[-1], "10 file(s): 1 PASS, 2 PASS WITH NOTES, 7 FAIL")

    def test_input_not_changed(self):
        path = os.path.join(self.tmp, "grip_open.stl")
        with open(path, "rb") as fh:
            before = fh.read()
        checks.check_file(path, self.profs["utensil-grip"])
        with open(path, "rb") as fh:
            self.assertEqual(fh.read(), before)


if __name__ == "__main__":
    unittest.main()
