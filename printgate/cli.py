"""Command line: check, profiles, generate, demo."""

import argparse
import os
import sys

from printgate import checks, profiles, report, samples

EXIT_OK, EXIT_FAIL, EXIT_USAGE = 0, 1, 2
DEMO_DIR = "demo-out"
DEMO_PROFILE = "utensil-grip"


class UsageError(Exception):
    pass


def parse_bed(text):
    parts = text.lower().split("x")
    try:
        vals = [float(p) for p in parts]
    except ValueError:
        vals = []
    if len(vals) != 3 or any(v <= 0 for v in vals):
        raise UsageError("--bed must look like 200x200x200 (three positive numbers in mm)")
    return tuple(vals)


def collect(paths):
    """Expand folders to their *.stl files (not recursive, sorted by name)."""
    files = []
    for p in paths:
        if os.path.isdir(p):
            names = sorted(n for n in os.listdir(p) if n.lower().endswith(".stl")
                           and os.path.isfile(os.path.join(p, n)))
            files += [os.path.join(p, n) for n in names]
        elif os.path.isfile(p):
            files.append(p)
        else:
            raise UsageError("no such file or folder: %s" % p)
    if not files:
        raise UsageError("no STL files found")
    return files


def load_profiles(path):
    try:
        return profiles.load(path)
    except profiles.ProfileError:
        raise
    except (OSError, ValueError) as exc:
        raise UsageError("cannot read profile file: %s" % exc)


def run_check(paths, profile_name, profile_file=None, bed=checks.DEFAULT_BED, fmt="text", out=None):
    profs = load_profiles(profile_file)
    if profile_name not in profs:
        raise UsageError("unknown profile '%s' (known: %s)" % (profile_name, ", ".join(sorted(profs))))
    records = [checks.check_file(f, profs[profile_name], bed) for f in collect(paths)]
    if fmt == "json":
        text = report.to_json(records)
    elif fmt == "html":
        text = report.to_html(records, profile_name)
    else:
        text = report.to_text(records)
    if out:
        folder = os.path.dirname(out)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print("wrote %s" % out)
        print(report.summary_line(records))
    else:
        sys.stdout.write(text)
    return records


def profiles_table(profile_file=None):
    profs = load_profiles(profile_file)
    rows = [("name", "max_size", "min_size", "min_wall", "warn_wall", "max_shells")]
    for p in profs.values():
        rows.append((p["name"], ", ".join("%g" % v for v in p["max_size"]),
                     ", ".join("%g" % v for v in p["min_size"]), "%g" % p["min_wall"],
                     "%g" % p["warn_wall"], str(p["max_shells"])))
    widths = [max(len(r[k]) for r in rows) for k in range(len(rows[0]))]
    return "\n".join("  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip() for r in rows) + "\n"


def build_parser():
    ap = argparse.ArgumentParser(prog="printgate", description="Check STL files against a device profile.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="check STL files or folders")
    c.add_argument("paths", nargs="+", metavar="PATH")
    c.add_argument("--profile", required=True)
    c.add_argument("--profiles", dest="profile_file")
    c.add_argument("--bed", default="200x200x200")
    c.add_argument("--format", choices=["text", "json", "html"], default="text")
    c.add_argument("-o", dest="out")
    p = sub.add_parser("profiles", help="list profiles and their limits")
    p.add_argument("--profiles", dest="profile_file")
    g = sub.add_parser("generate", help="write the synthetic samples")
    g.add_argument("dir")
    sub.add_parser("demo", help="generate samples into demo-out/ and check them")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "check":
            records = run_check(args.paths, args.profile, args.profile_file, parse_bed(args.bed),
                                args.format, args.out)
            return EXIT_FAIL if any(r["result"] == "FAIL" for r in records) else EXIT_OK
        if args.cmd == "profiles":
            sys.stdout.write(profiles_table(args.profile_file))
            return EXIT_OK
        if args.cmd == "generate":
            for path in samples.generate(args.dir):
                print("wrote %s" % path)
            return EXIT_OK
        # demo: the samples fail on purpose, so the demo itself exits 0.
        samples.generate(DEMO_DIR)
        run_check([DEMO_DIR], DEMO_PROFILE)
        return EXIT_OK
    except (UsageError, profiles.ProfileError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return EXIT_USAGE
