"""Text, JSON, and HTML reports."""

import html
import json


def summarize(records):
    return {
        "pass": sum(1 for r in records if r["result"] == "PASS"),
        "notes": sum(1 for r in records if r["result"] == "PASS WITH NOTES"),
        "fail": sum(1 for r in records if r["result"] == "FAIL"),
    }


def summary_line(records):
    s = summarize(records)
    return "%d file(s): %d PASS, %d PASS WITH NOTES, %d FAIL" % (
        len(records), s["pass"], s["notes"], s["fail"])


def to_text(records):
    lines = []
    for r in records:
        lines.append("%s: %s" % (r["file"], r["result"]))
        for f in r["findings"]:
            lines.append("  [%s %s] %s" % (f["id"], f["severity"], f["title"]))
            lines.append("  What it means: " + f["meaning"])
            lines.append("  What to do: " + f["action"])
            lines.append("  Data: " + str(f["data"]))
        lines.append("")
    lines.append(summary_line(records))
    return "\n".join(lines) + "\n"


def to_json(records):
    return json.dumps({"files": records, "summary": summarize(records)}, indent=2) + "\n"


BADGE_CLASS = {"PASS": "pass", "PASS WITH NOTES": "notes", "FAIL": "fail"}

STYLE = """
body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 900px; padding: 0 1rem;
       color: #1d2433; background: #fff; }
h1 { font-size: 1.5rem; }
.file { border: 1px solid #d5d9e0; border-radius: 8px; padding: 1rem; margin: 1rem 0; }
.file h2 { font-size: 1.1rem; margin: 0 0 .5rem; word-break: break-all; }
.badge { display: inline-block; padding: .15rem .6rem; border-radius: 999px; font-weight: 600;
         font-size: .85rem; color: #fff; margin-left: .5rem; }
.pass { background: #1f7a3a; } .notes { background: #9a6700; } .fail { background: #b42318; }
.facts { color: #4a5568; font-size: .9rem; }
.finding { border-left: 4px solid #d5d9e0; padding: .25rem .75rem; margin: .75rem 0; }
.finding.error { border-color: #b42318; } .finding.warning { border-color: #9a6700; }
.finding p { margin: .2rem 0; }
.id { font-family: ui-monospace, monospace; font-size: .85rem; color: #4a5568; }
.note { font-size: .85rem; color: #4a5568; margin-top: 2rem; }
"""


def _facts(r):
    if r["size"] is None:
        return "No size data."
    wall = "none found below the check range" if r["min_wall_mm"] is None else "%.2f mm" % r["min_wall_mm"]
    return "Size %s mm. Triangles %d. Pieces %s. Thinnest wall %s." % (
        " x ".join("%.1f" % v for v in r["size"]), r["triangles"], r["shells"], wall)


def to_html(records, profile_name=""):
    e = html.escape
    parts = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>Print QA Report</title><style>%s</style></head><body>" % STYLE,
             "<h1>Print QA report</h1>",
             "<p>Profile: <strong>%s</strong>. %s</p>" % (e(profile_name), e(summary_line(records)))]
    for r in records:
        parts.append('<div class="file"><h2>%s<span class="badge %s">%s</span></h2>'
                     % (e(r["file"]), BADGE_CLASS[r["result"]], e(r["result"])))
        parts.append('<p class="facts">%s</p>' % e(_facts(r)))
        for f in r["findings"]:
            parts.append('<div class="finding %s"><p><strong>%s</strong> <span class="id">%s %s</span></p>'
                         '<p>What it means: %s</p><p>What to do: %s</p><p class="id">Data: %s</p></div>'
                         % (e(f["severity"]), e(f["title"]), e(f["id"]), e(f["severity"]),
                            e(f["meaning"]), e(f["action"]), e(str(f["data"]))))
        parts.append("</div>")
    parts.append('<p class="note">A PASS means the file passed these checks. It does not mean the device '
                 "is safe or fits the user. This tool is not a medical device.</p>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"
