"""Synthetic sample meshes (all sizes in mm)."""

import math
import os

from printgate import stl

SEGMENTS = 48


def tube(outer_d, inner_d, length, segments=SEGMENTS):
    """Hollow tube along Z with flat annular ends. Faces wind outward."""
    ro, ri = outer_d / 2.0, inner_d / 2.0

    def ring(r, z):
        return [(r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z)
                for i in range(segments)]

    o0, o1, i0, i1 = ring(ro, 0.0), ring(ro, length), ring(ri, 0.0), ring(ri, length)
    tris = []
    for i in range(segments):
        j = (i + 1) % segments
        tris += [(o0[i], o0[j], o1[j]), (o0[i], o1[j], o1[i])]  # outer side
        tris += [(i0[i], i1[j], i0[j]), (i0[i], i1[i], i1[j])]  # inner side
        tris += [(o0[i], i0[i], i0[j]), (o0[i], i0[j], o0[j])]  # bottom end
        tris += [(o1[i], i1[j], i1[i]), (o1[i], o1[j], i1[j])]  # top end
    return tris


def box(x0, y0, z0, x1, y1, z1):
    """Closed box with outward faces (12 triangles)."""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    tris = []
    for a, b, c, d in quads:
        tris += [(v[a], v[b], v[c]), (v[a], v[c], v[d])]
    return tris


def flip(tris):
    return [(a, c, b) for a, b, c in tris]


def scale(tris, k):
    return [tuple(tuple(c * k for c in p) for p in t) for t in tris]


def fin_cube():
    """20 mm cube with a two-sided fin on its top front edge. That edge has 4 faces."""
    a, b, c = (0.0, 0.0, 20.0), (20.0, 0.0, 20.0), (10.0, 10.0, 30.0)
    return box(0, 0, 0, 20, 20, 20) + [(a, b, c), (a, c, b)]


def sample_meshes():
    """Return [(file name, triangles, binary?)] in name order."""
    grip_ok = tube(30, 20, 100)
    return sorted([
        ("grip_ok.stl", grip_ok, True),
        ("grip_thin.stl", tube(30, 28.4, 100), True),
        ("grip_notes.stl", tube(30, 25.6, 100), True),
        ("grip_open.stl", grip_ok[:-1], True),
        ("grip_inches.stl", scale(grip_ok, 1 / 25.4), True),
        ("grip_huge.stl", tube(30, 20, 400), True),
        ("grip_flipped.stl", flip(grip_ok), True),
        ("fin.stl", fin_cube(), True),
        ("two_parts.stl", box(0, 0, 0, 20, 20, 60) + box(30, 0, 0, 50, 20, 60), True),
        ("ascii_cube.stl", box(0, 0, 0, 20, 20, 20), False),
    ])


def generate(folder):
    """Write every sample into `folder`. Return the paths in name order."""
    os.makedirs(folder, exist_ok=True)
    paths = []
    for name, tris, binary in sample_meshes():
        path = os.path.join(folder, name)
        if binary:
            stl.write_binary(path, tris)
        else:
            stl.write_ascii(path, tris, name="ascii_cube")
        paths.append(path)
    return paths
