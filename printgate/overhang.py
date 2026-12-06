"""Overhang share: how much surface area faces down with nothing under it."""

from printgate import mesh

LIMIT_COS = 0.5 ** 0.5  # cos(45 degrees)
FLAT_TOL = 0.01  # mm: faces this close to the lowest point rest on the bed
DIRECTIONS = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0),
              "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


def _area(verts, face):
    a, b, c = (verts[i] for i in face)
    return mesh.length(mesh.cross(mesh.sub(b, a), mesh.sub(c, a))) / 2


def shares(verts, faces):
    """Return {direction: overhang share} for the six axis-aligned up directions."""
    total = sum(_area(verts, f) for f in faces)
    out = {}
    for name, up in DIRECTIONS.items():
        low = min(mesh.dot(v, up) for v in verts)
        area = 0.0
        for f in faces:
            n = mesh.face_normal(verts, f)
            if n is None or mesh.dot(n, up) >= -LIMIT_COS:
                continue
            if max(mesh.dot(verts[i], up) for i in f) <= low + FLAT_TOL:
                continue  # the face rests on the lowest point
            area += _area(verts, f)
        out[name] = area / total if total > 0 else 0.0
    return out


def lowest_share(verts, faces):
    return min(shares(verts, faces).values())
