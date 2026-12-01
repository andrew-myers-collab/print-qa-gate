"""Mesh health: weld, edges, orientation, volume, shells, degenerate faces."""

WELD = 1e-5  # weld grid in mm
MIN_AREA = 1e-9  # mm2


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def length(a):
    return dot(a, a) ** 0.5


def weld(tris):
    """Merge corners on a 1e-5 mm grid. Return (verts, faces)."""
    index, verts, faces = {}, [], []
    for tri in tris:
        ids = []
        for v in tri:
            key = tuple(int(round(c / WELD)) for c in v)
            if key not in index:
                index[key] = len(verts)
                verts.append(tuple(float(c) for c in v))
            ids.append(index[key])
        faces.append(tuple(ids))
    return verts, faces


def face_normal(verts, face):
    """Unit normal from the winding order, or None for a zero-area face."""
    a, b, c = (verts[i] for i in face)
    n = cross(sub(b, a), sub(c, a))
    size = length(n)
    return tuple(x / size for x in n) if size > 0 else None


class _UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, i, j):
        self.parent[self.find(i)] = self.find(j)


def analyze(tris):
    """Return a dict with the mesh facts the checks need."""
    verts, faces = weld(tris)
    edges = {}  # (lo, hi) -> [uses, forward walks, backward walks, faces]
    degenerate = 0
    for fi, face in enumerate(faces):
        a, b, c = (verts[i] for i in face)
        area = length(cross(sub(b, a), sub(c, a))) / 2
        if len(set(face)) < 3 or area < MIN_AREA:
            degenerate += 1
        if len(set(face)) < 3:
            continue  # a face with two equal corners has no real edges
        for i in range(3):
            p, q = face[i], face[(i + 1) % 3]
            rec = edges.setdefault((min(p, q), max(p, q)), [0, 0, 0, []])
            rec[0] += 1
            rec[1 if p < q else 2] += 1
            rec[3].append(fi)

    open_edges = sum(1 for r in edges.values() if r[0] == 1)
    nonmanifold = sum(1 for r in edges.values() if r[0] >= 3)
    conflicts = sum(1 for r in edges.values() if r[1] > 1 or r[2] > 1)

    uf = _UnionFind(len(faces))
    for rec in edges.values():
        for other in rec[3][1:]:
            uf.union(rec[3][0], other)
    real = [fi for fi, f in enumerate(faces) if len(set(f)) == 3]
    shells = len({uf.find(fi) for fi in real})

    volume = 0.0
    for face in faces:
        a, b, c = (verts[i] for i in face)
        volume += dot(a, cross(b, c))
    volume /= 6.0

    lo = [min(v[k] for v in verts) for k in range(3)] if verts else [0.0] * 3
    hi = [max(v[k] for v in verts) for k in range(3)] if verts else [0.0] * 3
    return {
        "verts": verts,
        "faces": faces,
        "open_edges": open_edges,
        "nonmanifold_edges": nonmanifold,
        "conflict_edges": conflicts,
        "degenerate": degenerate,
        "volume": volume,
        "shells": shells,
        "bbox": lo + hi,
        "size": [hi[k] - lo[k] for k in range(3)],
    }
