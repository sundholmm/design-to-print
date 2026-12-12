"""Sample normal distances through an oriented shell. All coordinates in mm."""
import numpy as np


def dot(a, b):
    return np.einsum('ij,ij->i', a, b)


class BoundsTree:
    """Balanced binary hierarchy. Every row at a level splits along its widest axis."""
    def __init__(self, triangles):
        self.tri = triangles
        self.edge1 = triangles[:,1]-triangles[:,0]
        self.edge2 = triangles[:,2]-triangles[:,0]
        area = np.cross(self.edge1, self.edge2)
        double = np.linalg.norm(area, axis=1)
        self.normal = area/double[:,None]
        self.area = double/2
        self.centers = triangles.mean(axis=1)
        self.eps = np.ptp(triangles, axis=(0,1)).max()*1e-10
        # Power of two node count, padding by repeating a few triangle IDs.
        leaves = 1 << max(0, ((len(triangles)+7)//8-1).bit_length())
        width = (len(triangles)+leaves-1)//leaves
        ids = np.arange(leaves*width).reshape(1,-1) % len(triangles)
        self.levels = []
        low, high = triangles.min(axis=1), triangles.max(axis=1)
        while True:
            lo, hi = low[ids].min(axis=1), high[ids].max(axis=1)
            self.levels.append((lo-self.eps, hi+self.eps))
            if len(ids) == leaves:
                self.ids = ids
                break
            axis = (hi-lo).argmax(axis=1)
            order = np.argsort(self.centers[ids, axis[:,None]], axis=1, kind='stable')
            ids = np.take_along_axis(ids, order, axis=1).reshape(len(ids)*2,-1)

    def trace(self, points, directions, sources):
        """Return first positive intersection, rejecting ambiguous material exits."""
        ray = np.arange(len(points))
        node = np.zeros(len(ray), dtype=int)
        # Parallel axes impose no interval constraint when inside the slab.
        inv = np.divide(1., directions, out=np.zeros_like(points), where=directions != 0)
        for level, (lo, hi) in enumerate(self.levels):
            if level:
                ray = np.repeat(ray, 2)
                node = (node[:,None]*2 + [0,1]).ravel()
            if len(ray) > 500000:
                raise ValueError('Ray traversal budget exceeded. Split the model for review.')
            p, scale = points[ray], inv[ray]
            a, b = lo[node]-p, hi[node]-p
            inside = ((scale != 0) | ((a <= 0) & (b >= 0))).all(axis=1)
            a *= scale
            b *= scale
            enter = np.where(scale == 0, -np.inf, np.minimum(a,b)).max(axis=1)
            leave = np.where(scale == 0, np.inf, np.maximum(a,b)).min(axis=1)
            keep = inside & (leave >= np.maximum(enter, 0))
            ray, node = ray[keep], node[keep]
        faces = self.ids[node].ravel()
        ray = np.repeat(ray, self.ids.shape[1])
        # Do not prefilter by normal: skipping an awkward first boundary could
        # measure through air to a different rib.
        v = points[ray]-self.tri[faces,0]
        d = directions[ray]
        e1, e2 = self.edge1[faces], self.edge2[faces]
        p = np.cross(d, e2)
        q = np.cross(v, e1)
        det = dot(e1,p)
        scale = np.divide(1., det, out=np.zeros_like(det), where=det != 0)
        u, w, t = dot(v,p)*scale, dot(d,q)*scale, dot(e2,q)*scale
        ok = ((sources[ray] != faces) & (t > self.eps) &
              (u >= -1e-9) & (w >= -1e-9) & (u+w <= 1+1e-9))
        first = np.full(len(points), np.inf)
        np.minimum.at(first, ray[ok], t[ok])
        # If a ray lands on an edge, every tied face must agree on an exit.
        ambiguous = ok & (t <= first[ray]+self.eps) & (dot(d,self.normal[faces]) < 0.5)
        first[ray[ambiguous]] = np.nan
        first[~np.isfinite(first)] = np.nan
        return first

    def _patches(self, spacing):
        # Split large triangles into four equal-area subtriangles per level.
        # One centroid minimum per original triangle, even on very small fins.
        ids = np.arange(len(self.tri))
        tri = self.tri
        weights = self.area
        if np.sum(np.maximum(1, weights/spacing**2)) > 300000:
            raise ValueError('Sampling budget exceeded. Increase spacing.')
        while True:
            split = weights > spacing**2
            if not split.any():
                break
            if len(ids)+3*split.sum() > 300000:
                raise ValueError('Sampling budget exceeded. Increase spacing.')
            a,b,c = tri[split].transpose(1,0,2)
            ab,bc,ca = (a+b)/2, (b+c)/2, (c+a)/2
            sub = [np.stack(t, axis=1) for t in ((a,ab,ca),(ab,b,bc),(ca,bc,c),(ab,bc,ca))]
            tri = np.concatenate([tri[~split], *sub])
            ids = np.concatenate([ids[~split], np.tile(ids[split], 4)])
            weights = np.concatenate([weights[~split], np.tile(weights[split]/4, 4)])
        return tri.mean(axis=1), ids, weights

    def _distances(self, points, ids):
        values = np.empty(len(points))
        for start in range(0,len(ids),512):
            key = slice(start,start+512)
            values[key] = self.trace(points[key], -self.normal[ids[key]], ids[key])
        return values

    def samples(self, spacing):
        points, ids, weights = self._patches(spacing)
        return points, ids, weights, self._distances(points, ids)

    def paired_samples(self, spacing):
        """Share only unchanged original triangle centroids across resolutions."""
        fine = self.samples(spacing)
        if self.area.max() <= spacing**2:
            return fine, fine
        points, ids, weights = self._patches(spacing*2)
        # Each unsplit original contributes exactly one ray at either scale.
        # Index by face ID so the order of subdivided patches is immaterial.
        shared = self.area <= spacing**2
        keep = shared[ids]
        distances = np.empty(len(self.area))
        fine_keep = shared[fine[1]]
        distances[fine[1][fine_keep]] = fine[3][fine_keep]
        values = np.empty(len(points))
        values[keep] = distances[ids[keep]]
        values[~keep] = self._distances(points[~keep], ids[~keep])
        return fine, (points, ids, weights, values)


def summarize(tree, samples, spacing, minimum=None, line=None):
    points, faces, weights, values = samples
    valid = np.isfinite(values)
    info = dict(area_scale_mm=spacing, count=len(values), unknown=int((~valid).sum()),
                unknown_area_mm2=float(weights[~valid].sum()), minimum_mm=None)
    if valid.any():
        i = np.nanargmin(values)
        info.update(minimum_mm=float(values[i]), face=int(faces[i]), point_mm=points[i].tolist(),
                    hit_mm=(points[i]-values[i]*tree.normal[faces[i]]).tolist())
    for name, limit in [('design',minimum), ('line',line)]:
        if limit is None:
            continue
        # A horizontal floor is not an upright wall in the original +Z pose.
        applicable = np.ones(len(values),dtype=bool)
        if name == 'line':
            applicable = np.abs(tree.normal[faces,2]) < 1e-7
        below = applicable & (values < limit-1e-6)
        info[name] = dict(limit_mm=limit, below_samples=int(below.sum()),
                          below_surface_mm2=float(weights[below].sum()),
                          unknown_samples=int((applicable & ~valid).sum()))
    return info
