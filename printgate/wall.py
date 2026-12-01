"""Minimum wall thickness by ray casting (Moller-Trumbore) with a uniform grid."""

import math
from collections import defaultdict

from printgate.mesh import cross, dot, face_normal, sub

OFFSET = 1e-4  # mm, start point moves this far inside the surface
EPS = 1e-12


def ray_triangle(orig, d, a, b, c):
    """Return the distance t > 0 to the hit, or None. Both sides of the triangle count."""
    e1, e2 = sub(b, a), sub(c, a)
    p = cross(d, e2)
    det = dot(e1, p)
    if abs(det) < EPS:
        return None  # ray is parallel to the triangle
    inv = 1.0 / det
    s = sub(orig, a)
    u = dot(s, p) * inv
    if u < 0.0 or u > 1.0:
        return None
    q = cross(s, e1)
    v = dot(d, q) * inv
    if v < 0.0 or u + v > 1.0:
        return None
    t = dot(e2, q) * inv
    return t if t > EPS else None


class Grid:
    """Uniform grid of cell size `cell`. Each triangle goes in every cell its bbox touches."""

    def __init__(self, verts, faces, cell):
        self.cell = cell
        self.cells = defaultdict(list)
        for fi, face in enumerate(faces):
            pts = [verts[i] for i in face]
            lo = [math.floor(min(p[k] for p in pts) / cell) for k in range(3)]
            hi = [math.floor(max(p[k] for p in pts) / cell) for k in range(3)]
            for x in range(lo[0], hi[0] + 1):
                for y in range(lo[1], hi[1] + 1):
                    for z in range(lo[2], hi[2] + 1):
                        self.cells[(x, y, z)].append(fi)

    def candidates(self, p, q):
        """Triangle indexes in the cells that the segment p-q can touch."""
        lo = [math.floor(min(p[k], q[k]) / self.cell) for k in range(3)]
        hi = [math.floor(max(p[k], q[k]) / self.cell) for k in range(3)]
        found = set()
        for x in range(lo[0], hi[0] + 1):
            for y in range(lo[1], hi[1] + 1):
                for z in range(lo[2], hi[2] + 1):
                    found.update(self.cells.get((x, y, z), ()))
        return found


def nearest_hit(orig, d, verts, faces, candidates, limit):
    """Smallest hit distance within `limit` over the candidate faces, or None."""
    best = None
    for fi in candidates:
        a, b, c = (verts[i] for i in faces[fi])
        t = ray_triangle(orig, d, a, b, c)
        if t is not None and t <= limit and (best is None or t < best):
            best = t
    return best


def sample_ray(verts, face):
    """Start point and direction for the ray of one face, or None for a zero-area face."""
    n = face_normal(verts, face)
    if n is None:
        return None
    a, b, c = (verts[i] for i in face)
    centroid = tuple((a[k] + b[k] + c[k]) / 3.0 for k in range(3))
    d = (-n[0], -n[1], -n[2])
    orig = tuple(centroid[k] + OFFSET * d[k] for k in range(3))
    return orig, d


def min_wall(verts, faces, warn_wall, samples):
    """Return (thickness_mm, face_index) of the thinnest wall found, or (None, None).

    A ray with no hit within L = 2 * warn_wall counts as thick enough.
    """
    limit = 2.0 * warn_wall
    grid = Grid(verts, faces, limit)
    stride = max(1, math.ceil(len(faces) / samples))
    best, best_face = None, None
    for fi in range(0, len(faces), stride):
        ray = sample_ray(verts, faces[fi])
        if ray is None:
            continue
        orig, d = ray
        end = tuple(orig[k] + limit * d[k] for k in range(3))
        t = nearest_hit(orig, d, verts, faces, grid.candidates(orig, end), limit)
        if t is not None:
            thick = t + OFFSET  # distance from the surface, not from the start point
            if best is None or thick < best:
                best, best_face = thick, fi
    return best, best_face
