"""Read OBJ and 3MF files into triangles. Units are mm after reading."""

import os
import re
import xml.etree.ElementTree as ET
import zipfile

from printgate import stl

MAX_ENTRY = 200 * 1024 * 1024  # largest zip entry that is read, in bytes
UNITS = {"micron": 0.001, "millimeter": 1.0, "centimeter": 10.0,
         "inch": 25.4, "foot": 304.8, "meter": 1000.0}
EXTRA_EXTENSIONS = (".obj", ".3mf")


def read_model(path):
    """Read a model by file extension (.obj, .3mf, else STL). Raise StlError on failure."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".obj":
        return read_obj(path)
    if ext == ".3mf":
        return read_3mf(path)
    return stl.read_stl(path)


# ---- OBJ ----

def _obj_index(token, count, line):
    try:
        i = int(token.split("/")[0])
    except ValueError:
        raise stl.StlError("bad face index in: " + line.strip()[:60])
    if i < 0:
        i += count  # negative counts from the last vertex read so far
    elif i > 0:
        i -= 1
    else:
        i = -1  # index 0 does not exist in OBJ
    if i < 0 or i >= count:
        raise stl.StlError("face index out of range in: " + line.strip()[:60])
    return i


def parse_obj(data):
    """Return triangles from OBJ bytes. Polygons are fanned from the first corner."""
    verts, tris, faces = [], [], 0
    for line in data.decode("utf-8", errors="replace").splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "v":
            try:
                if len(parts) < 4:
                    raise ValueError
                verts.append(tuple(float(p) for p in parts[1:4]))
            except ValueError:
                raise stl.StlError("bad vertex line: " + line.strip()[:60])
        elif parts[0] == "f":
            ids = [_obj_index(p, len(verts), line) for p in parts[1:]]
            if len(ids) < 3:
                raise stl.StlError("face with fewer than 3 corners: " + line.strip()[:60])
            faces += 1
            for k in range(1, len(ids) - 1):
                tris.append((verts[ids[0]], verts[ids[k]], verts[ids[k + 1]]))
    if not verts or not faces:
        raise stl.StlError("the OBJ file has no vertices or no faces")
    return tris


def read_obj(path):
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise stl.StlError(str(exc))
    return parse_obj(data)


# ---- 3MF ----

def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _children(node, name):
    return [c for c in node if _local(c.tag) == name]


def _child(node, name):
    found = _children(node, name)
    return found[0] if found else None


def _read_entry(zf, name):
    """Read one zip entry. Refuse an entry over MAX_ENTRY, by its header or by its real size."""
    try:
        with zf.open(name) as fh:
            data = fh.read(MAX_ENTRY + 1)
    except (KeyError, zipfile.BadZipFile, RuntimeError, OSError) as exc:
        raise stl.StlError("cannot read %s in the 3MF file: %s" % (name, exc))
    if len(data) > MAX_ENTRY:
        raise stl.StlError("zip entry %s is larger than 200 MB" % name)
    return data


def _xml(data, name):
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise stl.StlError("bad XML in %s: %s" % (name, exc))


def _matrix(text):
    """Return the 12 numbers of a 3MF transform. None means identity."""
    if text is None:
        return None
    try:
        vals = [float(x) for x in text.split()]
    except ValueError:
        raise stl.StlError("bad transform: " + text[:60])
    if len(vals) != 12:
        raise stl.StlError("a transform needs 12 numbers")
    return vals


def _apply(m, p):
    """Row-vector rule of 3MF: p' = p * M + translation."""
    if m is None:
        return p
    x, y, z = p
    return (x * m[0] + y * m[3] + z * m[6] + m[9],
            x * m[1] + y * m[4] + z * m[7] + m[10],
            x * m[2] + y * m[5] + z * m[8] + m[11])


def _det(m):
    if m is None:
        return 1.0
    return (m[0] * (m[4] * m[8] - m[5] * m[7]) - m[1] * (m[3] * m[8] - m[5] * m[6])
            + m[2] * (m[3] * m[7] - m[4] * m[6]))


def _compose(first, second):
    """Transform that applies `first`, then `second`."""
    if first is None:
        return second
    if second is None:
        return first
    rows = [(first[0:3]), first[3:6], first[6:9]]
    out = []
    for r in rows:
        out += [sum(r[k] * second[3 * k + c] for k in range(3)) for c in range(3)]
    t = first[9:12]
    out += [sum(t[k] * second[3 * k + c] for k in range(3)) + second[9 + c] for c in range(3)]
    return out


def _mesh_triangles(obj):
    mesh = _child(obj, "mesh")
    vnode, tnode = _child(mesh, "vertices"), _child(mesh, "triangles")
    if vnode is None or tnode is None:
        raise stl.StlError("a mesh has no vertices or no triangles")
    try:
        verts = [(float(v.get("x")), float(v.get("y")), float(v.get("z")))
                 for v in _children(vnode, "vertex")]
    except (TypeError, ValueError):
        raise stl.StlError("bad vertex in the 3MF file")
    tris = []
    for t in _children(tnode, "triangle"):
        try:
            ids = [int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))]
        except (TypeError, ValueError):
            raise stl.StlError("bad triangle in the 3MF file")
        if any(i < 0 or i >= len(verts) for i in ids):
            raise stl.StlError("triangle index out of range in the 3MF file")
        tris.append(tuple(verts[i] for i in ids))
    return tris


def _find_model_part(zf):
    rels = _xml(_read_entry(zf, "_rels/.rels"), "_rels/.rels")
    for rel in rels.iter():
        if _local(rel.tag) == "Relationship" and (rel.get("Type") or "").endswith("/3dmodel"):
            target = (rel.get("Target") or "").lstrip("/")
            if target:
                return target
    raise stl.StlError("the 3MF file has no start part")


def parse_3mf(path):
    """Return triangles in mm for every build item of a 3MF file."""
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise stl.StlError("cannot open the 3MF file: %s" % exc)
    with zf:
        for info in zf.infolist():
            if info.file_size > MAX_ENTRY:
                raise stl.StlError("zip entry %s is larger than 200 MB" % info.filename)
        part = _find_model_part(zf)
        root = _xml(_read_entry(zf, part), part)
    unit = root.get("unit", "millimeter")
    if unit not in UNITS:
        raise stl.StlError("unknown unit: " + unit[:20])
    k = UNITS[unit]
    resources, build = _child(root, "resources"), _child(root, "build")
    if resources is None or build is None:
        raise stl.StlError("the 3MF file has no resources or no build")
    objects = {o.get("id"): o for o in _children(resources, "object")}

    def triangles_of(obj, matrix):
        """Triangles of one object with `matrix` applied (one level of components)."""
        if _child(obj, "mesh") is not None:
            tris = _mesh_triangles(obj)
            flip = _det(matrix) < 0  # a mirror turns the faces inside out
            return [tuple(_apply(matrix, p) for p in ((a, c, b) if flip else (a, b, c)))
                    for a, b, c in tris]
        return None

    out = []
    for item in _children(build, "item"):
        obj = objects.get(item.get("objectid"))
        if obj is None:
            raise stl.StlError("a build item names an object that does not exist")
        if obj.get("type", "model") != "model":
            continue
        top = _matrix(item.get("transform"))
        got = triangles_of(obj, top)
        if got is not None:
            out += got
            continue
        comps = _child(obj, "components")
        if comps is None:
            raise stl.StlError("an object has no mesh and no components")
        for comp in _children(comps, "component"):
            if any(_local(a) == "path" for a in comp.attrib):
                raise stl.StlError("components in other files are not supported")
            target = objects.get(comp.get("objectid"))
            if target is None:
                raise stl.StlError("a component names an object that does not exist")
            sub = triangles_of(target, _compose(_matrix(comp.get("transform")), top))
            if sub is None:
                raise stl.StlError("components nested deeper than one level are not supported")
            out += sub
    return [tuple(tuple(c * k for c in p) for p in t) for t in out]


def read_3mf(path):
    return parse_3mf(path)
