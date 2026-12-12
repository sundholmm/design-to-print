"""Static geometric cues from a triangulated solid. No process or strength model."""
import numpy as np
import shapely as geo

from .thickness import dot


def unit(vector):
    v = np.asarray(vector, dtype=float)
    if v.shape != (3,) or not np.isfinite(v).all() or not np.any(v):
        raise ValueError('Expected a finite nonzero 3-vector')
    v = v/np.abs(v).max()
    return v/np.linalg.norm(v)


def frame(up):
    z = unit(up)
    base = np.eye(3)[np.argmin(np.abs(z))]
    y = unit(np.cross(z, base))
    return np.array([np.cross(y, z), y, z])


def centroid(tree):
    # Work in local coordinates for models far from the origin.
    origin = tree.tri[0,0]
    volume = dot(tree.tri[:,0]-origin,tree.normal)*tree.area/3
    return origin + np.average(tree.centers-origin, axis=0, weights=volume)*.75


def face_angles(tree, up):
    vertical = tree.tri @ up
    bed = vertical.max(axis=1) <= vertical.min()+tree.eps
    down = np.clip(-tree.normal @ up, 0, 1)
    down[bed | (down < 1e-10)] = 0
    return bed, down, np.degrees(np.arcsin(down))


def evaluate(tree, label, matrix, center, angle, tension):
    z = matrix[2]
    bed, down, angles = face_angles(tree,z)
    xyz = tree.tri.reshape(-1,3) @ matrix.T
    low, high = xyz.min(axis=0), xyz.max(axis=0)
    margin = None
    if bed.any():
        base = tree.tri[bed].reshape(-1,3) @ matrix[:2].T
        hull = geo.MultiPoint(base).convex_hull
        projected = geo.Point(matrix[:2] @ center)
        if hull.area:
            margin = float(projected.distance(hull.boundary))*(1 if hull.covers(projected) else -1)
    warnings = []
    if margin is None:
        warnings.append('No planar bed contact')
    elif margin <= tree.eps:
        warnings.append('Uniform solid centroid outside or on the contact hull boundary')
    selected = down > 0 if angle is None else angles > angle+1e-8
    projection = down*tree.area
    item = dict(up=label, rotation=matrix.tolist(), translation_mm=(-low).tolist(),
                size_mm=(high-low).tolist(), height_mm=float(high[2]-low[2]),
                contact_mm2=float(tree.area[bed].sum()), centroid_margin_mm=margin,
                downward_mm2=float(tree.area[down>0].sum()),
                projected_down_mm2=float(projection.sum()), max_angle_deg=float(angles.max()),
                review_area_mm2=float(tree.area[selected].sum()), warnings=warnings,
                review_projection_mm2=float(projection[selected].sum()))
    if tension is not None:
        item['tension_normal_fraction'] = float(abs(z @ tension))
    if selected.any():
        i = int(np.argmax(projection*selected))
        item['example_face'] = i
        item['example_point_mm'] = tree.centers[i].tolist()
    return item, angles, bed


def poses(tree, angle=None, tension=None, up=None):
    """Offer all tied orientations, and retain every per-face angle for the report."""
    frames = {sign+name: frame(v*k) for name,v in zip('ZYX',np.eye(3)[::-1])
              for sign,k in [('+',1),('-',-1)]}
    if up is not None:
        frames['custom'] = frame(up)
    center = centroid(tree)
    results, maps = [], {}
    for label, matrix in frames.items():
        item, angles, bed = evaluate(tree,label,matrix,center,angle,tension)
        results.append(item)
        maps[label] = (angles,bed)

    def cost(row):
        return (round(row.get('tension_normal_fraction',0),6),
                round(row['review_projection_mm2'],6), round(row['projected_down_mm2'],6),
                -round(row['contact_mm2'],4), round(row['height_mm'],6))

    eligible = sorted([row for row in results if not row['warnings']], key=cost)
    best = [r['up'] for r in eligible if cost(r)==cost(eligible[0])]
    for row in results:
        row['tradeoffs'] = []
        if not eligible or row['up'] in best:
            continue
        lead = eligible[0]
        if row.get('tension_normal_fraction',0) > lead.get('tension_normal_fraction',0)+1e-6:
            row['tradeoffs'].append('More of the stated tensile direction crosses layers')
        if row['review_projection_mm2'] > lead['review_projection_mm2']+1e-6:
            row['tradeoffs'].append('More exposed downward projection')
        if row['contact_mm2'] < lead['contact_mm2']-1e-4:
            row['tradeoffs'].append('Less bed contact')
        if row['height_mm'] > lead['height_mm']+1e-6:
            row['tradeoffs'].append('Taller build')
    return dict(centroid_mm=center.tolist(), shortlist=best, candidates=results), maps


def roots(tree, ids=None):
    """Group sharp re-entrant edges by endpoints. Report locations in input axes."""
    a = tree.tri.reshape(-1,3)
    b = np.roll(tree.tri,-1,axis=1).reshape(-1,3)
    # Opposite winding gives exactly one mate for each directed edge.
    if ids is None:
        _, ids = np.unique(a,axis=0,return_inverse=True)
    other = np.roll(ids.reshape(-1,3),-1,axis=1).ravel()
    pairs = np.lexsort((np.maximum(ids,other), np.minimum(ids,other))).reshape(-1,2)
    i,j = pairs.T
    n,m = tree.normal[i//3], tree.normal[j//3]
    length = np.linalg.norm(b[i]-a[i],axis=1)
    sine = dot(np.cross(n,m),b[i]-a[i])/length
    turn = np.degrees(np.arctan2(sine,dot(n,m)))
    # Ignore tiny changes in tangent along tessellated fillets.
    idx = np.flatnonzero(turn <= -45+1e-7)
    idx = idx[np.argsort(-length[idx])]
    return [dict(start_mm=a[i[k]].tolist(), end_mm=b[i[k]].tolist(),
                 length_mm=float(length[k]), turn_deg=float(-turn[k]),
                 faces=[int(i[k]//3),int(j[k]//3)]) for k in idx]


def profiles(tree, count=41):
    """Signed area from oriented cut segments, including holes, along each input axis."""
    out = {}
    for axis,name in enumerate('XYZ'):
        p = tree.tri[:,:,(axis+1)%3]
        q = tree.tri[:,:,(axis+2)%3]
        z = tree.tri[:,:,axis]
        low, high = z.min(),z.max()
        p, q = p-p.min(), q-q.min()
        bottom, top = z.min(axis=1), z.max(axis=1)
        offsets = low+(np.arange(count)+.5)*(high-low)/count
        areas = []
        for h in offsets:
            # Half-open plane convention for sections exactly through vertices.
            active = (bottom <= h) & (top > h)
            above = z[active] > h
            u = np.argmax(above & ~np.roll(above,-1,axis=1),axis=1)
            v = np.argmax(~above & np.roll(above,-1,axis=1),axis=1)
            def cut(k):
                i = np.flatnonzero(active)
                j = (k+1)%3
                t = (h-z[i,k])/(z[i,j]-z[i,k])
                return [f[i,k]+t*(f[i,j]-f[i,k]) for f in (p,q)]
            x,y = cut(u)
            xx,yy = cut(v)
            areas.append(float(abs(np.sum(x*yy-y*xx))/2))
        smaller_peak = np.minimum(np.maximum.accumulate(areas),np.maximum.accumulate(areas[::-1])[::-1])
        ratios = np.divide(areas,smaller_peak,out=np.ones(count),where=smaller_peak > 0)
        k = int(ratios.argmin())
        neck = None
        if ratios[k] <= .8:
            neck = dict(at_mm=float(offsets[k]), area_mm2=areas[k], smaller_peak_mm2=float(smaller_peak[k]),
                        reduction_fraction=float(1-ratios[k]))
        out[name] = dict(offsets_mm=offsets.tolist(), areas_mm2=areas, neck=neck)
    return out
