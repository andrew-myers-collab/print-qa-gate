"""Run every check on one file and decide the result."""

from printgate import formats, mesh, overhang, stl, wall
from printgate.messages import finding

INCH = 25.4
DEFAULT_BED = (200.0, 200.0, 200.0)


def _fmt(values):
    return " x ".join("%.2f" % v for v in values)


def decide(findings):
    """FAIL if any error; PASS WITH NOTES if only warnings; else PASS."""
    severities = {f["severity"] for f in findings}
    if "error" in severities:
        return "FAIL"
    if "warning" in severities:
        return "PASS WITH NOTES"
    return "PASS"


def _empty_record(path):
    return {"file": path, "result": None, "triangles": 0, "bbox": None, "size": None,
            "volume_mm3": None, "shells": None, "min_wall_mm": None, "findings": []}


def check_triangles(path, tris, profile, bed=DEFAULT_BED):
    """Check a list of triangles. Return the record for the report."""
    rec = _empty_record(path)
    out = rec["findings"]
    rec["triangles"] = len(tris)
    if not tris:
        out.append(finding("MESH001", "the file has 0 triangles"))
        rec["result"] = decide(out)
        return rec

    m = mesh.analyze(tris)
    rec["bbox"] = [round(x, 4) for x in m["bbox"]]
    rec["size"] = [round(x, 4) for x in m["size"]]
    rec["volume_mm3"] = round(m["volume"], 3)
    rec["shells"] = m["shells"]

    if m["open_edges"]:
        out.append(finding("MESH002", "%d open edge(s)" % m["open_edges"]))
    if m["nonmanifold_edges"]:
        out.append(finding("MESH003", "%d edge(s) shared by 3 or more faces" % m["nonmanifold_edges"]))
    if m["conflict_edges"]:
        out.append(finding("MESH004", "%d edge(s) walked the same way by two faces" % m["conflict_edges"]))
    if m["degenerate"]:
        out.append(finding("MESH005", "%d face(s) with no area" % m["degenerate"]))
    closed = not (m["open_edges"] or m["nonmanifold_edges"] or m["conflict_edges"])
    if closed and m["volume"] < 0:
        out.append(finding("MESH006", "volume %.1f mm3 (below zero)" % m["volume"]))

    size = sorted(m["size"], reverse=True)
    max_size, min_size = profile["max_size"], profile["min_size"]
    limits = "part %s mm, profile %s" % (_fmt(size), "%s")
    if any(size[k] > max_size[k] for k in range(3)):
        out.append(finding("SIZE001", limits % ("max " + _fmt(max_size) + " mm")))
    if any(size[k] < min_size[k] for k in range(3)):
        out.append(finding("SIZE002", limits % ("min " + _fmt(min_size) + " mm")))
    bed_sorted = sorted(bed, reverse=True)
    if any(size[k] > bed_sorted[k] for k in range(3)):
        out.append(finding("SIZE003", "part %s mm, bed %s mm" % (_fmt(size), _fmt(bed_sorted))))
    scaled = [s * INCH for s in size]
    if all(scaled[k] <= max_size[k] for k in range(3)) and size[0] < min_size[0]:
        out.append(finding("UNIT001", "times 25.4 the part is %s mm" % _fmt(scaled)))

    # The wall check has no meaning on an open or non-manifold mesh.
    if not (m["open_edges"] or m["nonmanifold_edges"]):
        thick, face = wall.min_wall(m["verts"], m["faces"], profile["warn_wall"],
                                    profile["wall_samples"])
        rec["min_wall_mm"] = None if thick is None else round(thick, 4)
        if thick is not None and thick < profile["min_wall"]:
            out.append(finding("WALL001", "min wall %.2f mm at face %d (limit %.2f mm)"
                               % (thick, face, profile["min_wall"])))
        elif thick is not None and thick < profile["warn_wall"]:
            out.append(finding("WALL002", "min wall %.2f mm at face %d (note below %.2f mm)"
                               % (thick, face, profile["warn_wall"])))

    if m["shells"] > profile["max_shells"]:
        out.append(finding("SHELL001", "%d separate piece(s), profile allows %d"
                           % (m["shells"], profile["max_shells"])))
    if "max_overhang_share" in profile:
        share = overhang.lowest_share(m["verts"], m["faces"])
        rec["overhang_share"] = round(share, 4)
        if share > profile["max_overhang_share"]:
            out.append(finding("OVER001", "overhang share %.1f%% (limit %.1f%%)"
                               % (share * 100, profile["max_overhang_share"] * 100)))
    rec["result"] = decide(out)
    return rec


def check_file(path, profile, bed=DEFAULT_BED):
    """Read one STL, OBJ, or 3MF file and check it. The file is never changed."""
    try:
        tris = formats.read_model(path)
    except stl.StlError as exc:
        rec = _empty_record(path)
        rec["findings"].append(finding("MESH001", str(exc)))
        rec["result"] = decide(rec["findings"])
        return rec
    return check_triangles(path, tris, profile, bed)
