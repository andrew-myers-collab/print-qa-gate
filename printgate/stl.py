"""Read and write STL files (binary and ASCII)."""

import struct


class StlError(Exception):
    """The file cannot be read as STL."""


def parse_stl(data):
    """Return a list of triangles ((x,y,z),(x,y,z),(x,y,z)) from raw bytes."""
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * count:
            return _parse_binary(data, count)
    return _parse_ascii(data)


def _parse_binary(data, count):
    tris = []
    for i in range(count):
        vals = struct.unpack_from("<12f", data, 84 + 50 * i)
        tris.append((vals[3:6], vals[6:9], vals[9:12]))
    return tris


def _parse_ascii(data):
    text = data.decode("ascii", errors="replace")
    verts = []
    for line in text.splitlines():
        parts = line.split()
        if parts and parts[0].lower() == "vertex":
            if len(parts) != 4:
                raise StlError("bad vertex line: " + line.strip()[:60])
            try:
                verts.append(tuple(float(p) for p in parts[1:]))
            except ValueError:
                raise StlError("bad number in vertex line: " + line.strip()[:60])
    if len(verts) % 3:
        raise StlError("vertex count %d is not a multiple of 3" % len(verts))
    return [tuple(verts[i:i + 3]) for i in range(0, len(verts), 3)]


def read_stl(path):
    """Read an STL file. Raise StlError when it cannot be read."""
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        raise StlError(str(exc))
    return parse_stl(data)


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    size = (n[0] ** 2 + n[1] ** 2 + n[2] ** 2) ** 0.5
    return tuple(x / size for x in n) if size else (0.0, 0.0, 0.0)


def write_binary(path, tris, header=b"printgate synthetic sample"):
    out = [header.ljust(80, b" ")[:80], struct.pack("<I", len(tris))]
    for a, b, c in tris:
        out.append(struct.pack("<12fH", *_normal(a, b, c), *a, *b, *c, 0))
    with open(path, "wb") as fh:
        fh.write(b"".join(out))


def write_ascii(path, tris, name="sample"):
    lines = ["solid " + name]
    for a, b, c in tris:
        lines.append("  facet normal %g %g %g" % _normal(a, b, c))
        lines.append("    outer loop")
        for v in (a, b, c):
            lines.append("      vertex %r %r %r" % tuple(float(x) for x in v))
        lines.append("    endloop")
        lines.append("  endfacet")
    lines.append("endsolid " + name)
    with open(path, "w", encoding="ascii", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
