"""Helpers for the round 1 tests: OBJ and 3MF writers, extra shapes."""

import contextlib
import io
import zipfile

from printgate import cli
from printgate.samples import box

RELS = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = cli.main(argv)
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def write_obj(path, tris):
    """Write triangles as an OBJ file with one v line per corner."""
    lines = []
    for i, tri in enumerate(tris):
        lines += ["v %r %r %r" % tuple(float(c) for c in p) for p in tri]
        lines.append("f %d %d %d" % (3 * i + 1, 3 * i + 2, 3 * i + 3))
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def mesh_xml(tris):
    """Return the <mesh> XML text for triangles (one vertex per corner)."""
    verts, idx = [], []
    for tri in tris:
        idx.append([len(verts) + k for k in range(3)])
        verts += list(tri)
    v = "".join('<vertex x="%r" y="%r" z="%r"/>' % tuple(float(c) for c in p) for p in verts)
    t = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(i) for i in idx)
    return "<mesh><vertices>%s</vertices><triangles>%s</triangles></mesh>" % (v, t)


def model_xml(resources, build, unit="millimeter"):
    return ('<?xml version="1.0"?><model unit="%s" xmlns="%s"><resources>%s</resources>'
            '<build>%s</build></model>' % (unit, NS, resources, build))


def write_3mf(path, model, rels=RELS):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        if rels is not None:
            zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model)


def simple_3mf(path, tris, transform=None, unit="millimeter"):
    """One mesh object and one build item."""
    attr = ' transform="%s"' % transform if transform else ""
    write_3mf(path, model_xml('<object id="1" type="model">%s</object>' % mesh_xml(tris),
                              '<item objectid="1"%s/>' % attr, unit))


def cube(size=20):
    return box(0, 0, 0, size, size, size)


def t_shape():
    """A closed T extruded 10 mm along Y: bar on top, stem below. Faces point outward."""
    pts = [(0, 20), (10, 20), (10, 0), (20, 0), (20, 20), (30, 20), (30, 30), (0, 30)]
    caps = [(0, 1, 7), (1, 6, 7), (1, 4, 6), (4, 5, 6), (1, 2, 3), (1, 3, 4)]  # cap triangles, XZ plane

    def p3(i, y):
        return (float(pts[i][0]), y, float(pts[i][1]))

    def area2(t):
        (ax, az), (bx, bz), (cx, cz) = (pts[i] for i in t)
        return (bx - ax) * (cz - az) - (bz - az) * (cx - ax)

    tris = []
    for t in caps:
        if area2(t) < 0:
            t = (t[0], t[2], t[1])
        tris.append((p3(t[0], 0.0), p3(t[1], 0.0), p3(t[2], 0.0)))  # front cap
        tris.append((p3(t[0], 10.0), p3(t[2], 10.0), p3(t[1], 10.0)))  # back cap
    for i in range(len(pts)):
        j = (i + 1) % len(pts)
        tris.append((p3(i, 0.0), p3(i, 10.0), p3(j, 10.0)))
        tris.append((p3(i, 0.0), p3(j, 10.0), p3(j, 0.0)))
    return tris


def jack():
    """Three crossing bars. Every direction has some overhang."""
    return box(-15, -3, -3, 15, 3, 3) + box(-3, -15, -3, 3, 15, 3) + box(-3, -3, -15, 3, 3, 15)
