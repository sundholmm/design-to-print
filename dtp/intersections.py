"""Exact triangle contacts for binary STL. Face numbers are zero-based file order."""
from collections import Counter
from fractions import Fraction

from .mesh import FACET, cross, dot, subtract


def interval(face, distances, axis):
    # Intersect a triangle with the other plane, projected along their common line.
    ends = [p[axis] for p, d in zip(face, distances) if not d]
    for i, d in enumerate(distances):
        e = distances[i-1]
        if d*e < 0:
            ends.append(Fraction(d*face[i-1][axis]-e*face[i][axis], d-e))
    return min(ends), max(ends)


def contact(a, b):
    """Integer coordinates on a common grid. Allow only common simplex contacts."""
    shared = set(a).intersection(b)
    if len(shared) == 3:
        return 'duplicate'
    na, nb = (cross(subtract(t[1],t[0]), subtract(t[2],t[0])) for t in (a,b))
    if not any(na) or not any(nb):
        return 'degenerate'
    da = [dot(nb, subtract(p,b[0])) for p in a]
    db = [dot(na, subtract(p,a[0])) for p in b]
    if any(min(d) > 0 or max(d) < 0 for d in (da,db)):
        return None
    if not any(da):
        # Separating axes in the common plane. On a supporting line the
        # intersection is the overlap of two exposed edges (or points).
        for t in (a,b):
            for i, p in enumerate(t):
                edge = subtract(p,t[i-1])
                n = cross(na,edge)
                la, lb = ([dot(n,q) for q in face] for face in (a,b))
                lo, hi = max(min(la),min(lb)), min(max(la),max(lb))
                if hi < lo:
                    return None
                if lo == hi:
                    if len(shared) == 2:
                        return None
                    x,y = ([dot(edge,q) for q,v in zip(face,l) if v == lo]
                           for face,l in ((a,la),(b,lb)))
                    length = min(max(x),max(y))-max(min(x),min(y))
                    return 'touch' if length > 0 or (length == 0 and not shared) else None
        return 'coplanar_overlap'
    if len(shared) == 2:
        return None
    direction = cross(na,nb)
    axis = max(range(3),key=lambda i: abs(direction[i]))
    x,y = interval(a,da,axis), interval(b,db,axis)
    length = min(x[1],y[1])-max(x[0],y[0])
    if length > 0:
        return 'crossing' if all(min(d)<0<max(d) for d in (da,db)) else 'touch'
    return 'touch' if length == 0 and not shared else None


def scan(data, budget=1500000):
    faces = [(r[3:6],r[6:9],r[9:12]) for r in FACET.iter_unpack(memoryview(data)[84:])]
    # Every float32 is an exact dyadic rational. Use one scale for the entire STL.
    points = {p for face in faces for p in face}
    scale = max(c.as_integer_ratio()[1] for p in points for c in p)
    grid = {p:tuple(int(c*scale) for c in p) for p in points}
    boxes = [[(min(c),max(c)) for c in zip(*f)] for f in faces]
    def tree(ids):
        if len(ids) == 1:
            return boxes[ids[0]], ids[0], None
        bounds = [(min(boxes[i][k][0] for i in ids),max(boxes[i][k][1] for i in ids))
                  for k in range(3)]
        axis = max(range(3),key=lambda k: bounds[k][1]-bounds[k][0])
        ids.sort(key=lambda i: sum(boxes[i][axis]))
        middle = len(ids)//2
        return bounds, tree(ids[:middle]), tree(ids[middle:])

    root = tree(list(range(len(faces))))
    counts, examples = Counter(), []
    candidates = visits = 0

    def result(complete):
        return dict(method='exact-stl-v1', complete=complete, candidates=candidates,
                    visits=visits, budget=budget, counts=dict(counts), first_pairs=examples)

    for i,box in enumerate(boxes):
        stack = [root]
        while stack:
            bounds,left,right = stack.pop()
            visits += 1
            if visits > 100*budget:
                return result(False)
            if any(u > y or x > v for (u,v),(x,y) in zip(box,bounds)):
                continue
            if right is not None:
                stack.extend((left,right))
                continue
            j = left
            if j <= i:
                continue
            if candidates >= budget:
                return result(False)
            candidates += 1
            kind = contact(tuple(map(grid.get,faces[i])),tuple(map(grid.get,faces[j])))
            if kind:
                counts[kind] += 1
                if len(examples) < 32:
                    examples.append(dict(faces=[i,j],kind=kind,triangles_mm=[faces[i],faces[j]]))
    return result(True)
