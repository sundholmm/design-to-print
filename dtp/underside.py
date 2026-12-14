"""Measure horizontal ledges on a checked STL in the proposed +Z build pose."""
from math import hypot, pi

from .mesh import FACET


def radial_run(points, area):
    """Estimate a full circular annulus only. Reject partial rings and sparse polygons."""
    if len(points) < 48:
        return None
    xs, ys = zip(*points)
    cx, cy = (min(xs)+max(xs))/2, (min(ys)+max(ys))/2
    radii = [hypot(x-cx,y-cy) for x,y in points]
    inner, outer = min(radii), max(radii)
    if inner <= .001 or outer-inner <= .01 or abs(pi*(outer**2-inner**2)-area) > .01*area:
        return None
    return outer-inner


def planes(data, topology):
    # Group by height above bed. A common height may contain several separate shelves.
    if len(data) < 84 or len(data) != 84 + FACET.size * int.from_bytes(data[80:84],'little'):
        raise ValueError('Invalid binary mesh length')
    bed = topology['min_mm'][2]
    areas, vertices = {}, {}
    for row in FACET.iter_unpack(memoryview(data)[84:]):
        x,y,z,u,v,w,a,b,c = row[3:12]
        if max(z,w,c)-min(z,w,c) > 1e-5 or min(z,w,c) <= bed+1e-5:
            continue
        area = ((v-y)*(a-x)-(u-x)*(b-y))/2
        if area > 0:
            level = round((z+w+c)/3-bed, 4)
            vertices.setdefault(level,set()).update(((x,y),(u,v),(a,b)))
            areas[level] = areas.get(level, 0.) + area
    return [dict(z_mm=z, area_mm2=area, ring_width_mm=radial_run(vertices[z],area))
            for z,area in sorted(areas.items())]


def comparison(before, after):
    def areas(report):
        return {p['z_mm']:p['area_mm2'] for p in report['ledges']}
    old, new = areas(before), areas(after)
    return dict(before_sha256=before['sha256'], after_sha256=after['sha256'],
                size_change_mm=[b-a for a,b in zip(before['topology']['size_mm'],after['topology']['size_mm'])],
                levels=[dict(z_mm=z, before_mm2=old.get(z,0), after_mm2=new.get(z,0))
                        for z in sorted(old.keys() | new.keys())],
                scope='Horizontal downward area above the bed in +Z. Check matching datums, '
                      'functional dimensions, local clearance, slopes and sliced paths separately.')


def decisions(report, digest):
    return dict(screen_sha256=digest, findings=[
        dict(**p, decision='pending', reason='', evidence='')
        for p in report['proposals']])


def unresolved(report, digest, record, artifact):
    if record.get('screen_sha256') != digest:
        return ['missing or stale design review']
    expected = decisions(report, digest)['findings']
    rows = record.get('findings')
    if not isinstance(rows,list) or len(rows) != len(expected):
        return ['incomplete design review']
    errors = []
    for i, (row, finding) in enumerate(zip(rows, expected)):
        if (not isinstance(row,dict) or any(row.get(k)!=v for k,v in report['proposals'][i].items())
                or row.get('decision') not in ('verified','retain','inapplicable')
                or not isinstance(row.get('reason'),str) or not row['reason'].strip()
                or not artifact(row.get('evidence'))):
            errors.append(f"unresolved finding {i+1} ({finding['action']})")
    return errors
