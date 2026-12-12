"""Consecutive geometric sections. This model does not read or predict extrusion paths."""
import math

import numpy as np
import shapely as geo

from . import mesh


def facets(data):
    n = int.from_bytes(data[80:84],'little')
    if not n or len(data) != 84+n*mesh.FACET.size:
        raise ValueError('Expected complete binary STL')
    return np.ndarray((n,4,3),'<f4',data,84,(mesh.FACET.size,12,4))


def triangles(data):
    return facets(data)[:,1:].astype(float)


def segments_at(tri, z, bounds=None):
    # Evaluate shared edges from low to high, including when a vertex is on the plane.
    if bounds is None:
        h = tri[:,:,2]
        bounds = h.min(axis=1),h.max(axis=1)
    selected = (bounds[0] <= z) & (bounds[1] > z)
    active = tri[selected]
    if not len(active):
        raise ValueError('Empty cross-section')
    starts, ends = active, np.roll(active,-1,axis=1)
    a = starts[:,:,2] <= z
    b = ends[:,:,2] <= z
    lo = np.where(a[:,:,None], starts, ends)[a != b]
    hi = np.where(a[:,:,None], ends, starts)[a != b]
    t = ((z-lo[:,2])/(hi[:,2]-lo[:,2]))[:,None]
    pairs = (lo[:,:2]+t*(hi[:,:2]-lo[:,:2])).reshape(-1,2,2)
    pairs = pairs[(pairs[:,0] != pairs[:,1]).any(axis=1)]
    return geo.multilinestrings(pairs)


def cut(tri, z, bounds=None):
    segments = segments_at(tri,z,bounds)
    area = geo.build_area(segments)
    if (area.is_empty or not area.is_valid or not segments.is_simple
            or not math.isclose(area.length, segments.length, rel_tol=1e-8)):
        raise ValueError('Unreliable section contours')
    return area


def stack(tri, layer, tolerance=.02):
    """Look for material extending beyond the preceding footprint by > tolerance mm."""
    if not math.isfinite(layer) or not .01 <= layer <= 2:
        raise ValueError('Use a geometric section interval from 0.01 to 2 mm')
    heights = tri[:,:,2]
    bounds = heights.min(axis=1), heights.max(axis=1)
    low, high = bounds[0].min(), bounds[1].max()
    count = math.ceil((high-low)/layer-1e-9)
    if count < 2 or count > 2000 or count*len(tri) > 50000000:
        raise ValueError('Choose an interval yielding 2–2000 sections and at most 50M face visits')
    changes = []
    previous = None
    for i in range(count):
        z = (low+i*layer+min(high,low+(i+1)*layer))/2
        area = cut(tri,z,bounds)
        if previous is None:
            base = area.area
        else:
            outside = area.difference(previous.buffer(tolerance))
            if outside.area > 1e-6:
                changes.append(dict(section=i+1, z_mm=float(z), area_mm2=outside.area,
                                    bounds_mm=list(outside.bounds)))
        previous = area
    return dict(interval_mm=layer, numerical_allowance_mm=tolerance, count=count,
                first_section_mm2=base, exposed=changes,
                peak_exposed_mm2=max((c['area_mm2'] for c in changes),default=0.))


def oriented(data, pose):
    """Only permit rigid axis permutations. Preserve face ordering, units and topology."""
    rot, shift = np.asarray(pose['rotation']),np.asarray(pose['translation_mm'])
    if (not np.isin(rot, [-1,0,1]).all() or not np.array_equal(rot @ rot.T,np.eye(3))
            or np.linalg.det(rot) != 1):
        raise ValueError('Expected a proper axis rotation')
    result = bytearray(data)
    records = facets(result)
    records[:] = records.astype(float) @ rot.T
    records[:,1:] = records[:,1:].astype(float)+shift
    restored = (triangles(result)-shift) @ rot
    if not np.allclose(restored,triangles(data),atol=.0001,rtol=0):
        raise ValueError('Transform exceeded float32 coordinate precision')
    return bytes(result)
