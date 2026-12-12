"""Independent, exact-coordinate checks for one binary STL shell."""
from hashlib import sha256
from math import fsum, isfinite
from struct import Struct

FACET = Struct('<12fH')


def subtract(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def inspect(data, expected, tolerance, volume, volume_tolerance):
    if len(expected) != 3 or not all(isfinite(x) and x > 0 for x in (*expected, volume)):
        raise ValueError('Expected positive finite extents and volume')
    if not all(isfinite(x) and x >= 0 for x in (tolerance, volume_tolerance)):
        raise ValueError('Invalid tolerance')
    return _inspect(data, expected, tolerance, volume, volume_tolerance)


def checked(data, budget=1500000):
    """Require a complete exact contact scan for downstream geometric analysis."""
    from .intersections import scan
    report = topology(data)
    result = report['intersections'] = scan(data, budget)
    if result['counts']:
        report['errors'].append('self-intersections')
    if not result['complete']:
        report['errors'].append('intersection scan incomplete')
    else:
        report['unchecked'].remove('self-intersections')
    report['volume_reliable'] = not report['errors']
    return report


def topology(data):
    """Check one shell without implying that an independent CAD target was provided."""
    return _inspect(data, None, None, None, None)


def _inspect(data, expected, tolerance, volume, volume_tolerance):
    count = int.from_bytes(data[80:84], 'little')
    if not count or len(data) != 84 + count * FACET.size:
        raise ValueError('Expected complete nonempty binary STL')
    edges = {}
    parent = list(range(count))
    contributions = []
    bad_normals = degenerate = 0

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, row in enumerate(FACET.iter_unpack(memoryview(data)[84:])):
        if not all(map(isfinite, row)):
            raise ValueError('Nonfinite coordinate or normal')
        normal, a, b, c = row[:3], row[3:6], row[6:9], row[9:12]
        if i == 0:
            low = high = origin = a
        area = cross(subtract(b, a), subtract(c, a))
        degenerate += not any(area)
        bad_normals += dot(normal, area) <= 0
        contributions.append(dot(subtract(a, origin), area) / 6)
        for u, v in ((a, b), (b, c), (c, a)):
            low = tuple(map(min, low, u))
            high = tuple(map(max, high, u))
            key = (u, v) if u < v else (v, u)
            first, uses, balance = edges.get(key, (i, 0, 0))
            edges[key] = (first, uses + 1, balance + (1 if u < v else -1))
            parent[root(i)] = root(first)

    size = subtract(high, low)
    signed = fsum(contributions)
    errors = []
    counters = dict(degenerate=degenerate, normal_conflicts=bad_normals,
                    unpaired_or_nonmanifold=sum(n != 2 for _, n, _ in edges.values()),
                    winding_conflicts=sum(n == 2 and b != 0 for _, n, b in edges.values()))
    errors.extend(k for k, v in counters.items() if v)
    shells = len({root(i) for i in range(count)})
    if shells != 1:
        errors.append('expected one edge-connected shell')
    if signed <= 0 or (volume is not None and abs(signed - volume) > volume_tolerance):
        errors.append('signed volume')
    if expected is not None and any(abs(x - y) > tolerance for x, y in zip(size, expected)):
        errors.append('extents')
    return dict(sha256=sha256(data).hexdigest(), triangles=count, shells=shells, **counters,
                assumed_units='mm', min_mm=low, max_mm=high, size_mm=size, signed_mm3=signed,
                expected_mm=expected, tolerance_mm=tolerance, expected_mm3=volume,
                tolerance_mm3=volume_tolerance, errors=errors,
                unchecked=['self-intersections', 'wall thickness', 'physical fit'])
