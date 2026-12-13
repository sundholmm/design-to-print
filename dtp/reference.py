"""Measure annotated coplanar photo features against a known rectangle."""
import argparse
import base64
import io
import json
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageOps
import shapely as geo
import workflow
from .paths import ROOT
from .redesign import write
from .support import triangles, cut


def calibration(corners_px,size_mm):
    points = np.asarray(corners_px,dtype=float)
    w,h = size_mm
    if (points.shape!=(4,2) or not np.isfinite(points).all() or not (0<w<=10000 and 0<h<=10000)):
        raise ValueError('Supply four ordered pixel corners and a known width and height in mm')
    poly = geo.Polygon(points)
    if (not poly.is_valid or poly.area<100 or not poly.equals(poly.convex_hull)
            or not poly.exterior.is_ccw):
        raise ValueError('Mark a convex rectangle clockwise from upper left in image coordinates')
    rows = []
    for (x,y),(u,v) in zip([(0,0),(w,0),(w,h),(0,h)],points):
        rows.extend([[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]])
    if np.linalg.cond(rows)>1e10:
        raise ValueError('Unstable reference. Use a more direct view')
    matrix = np.append(np.linalg.solve(rows,points.flatten()),1).reshape(3,3)
    return matrix


def project(matrix,point):
    x,y,z = matrix @ [*point,1]
    if abs(z)<1e-9 or not np.isfinite([x,y,z]).all():
        raise ValueError('Point outside projection')
    return float(x/z),float(y/z)


def measure(matrix,features,size_mm):
    inverse = np.linalg.inv(matrix)
    facts = {}
    for key,points in features.items():
        a,b = [project(inverse,p) for p in points]
        if any(not -1e-6<=v<=limit+1e-6 for p in (a,b) for v,limit in zip(p,size_mm)):
            raise ValueError('Keep measurements inside the reference plane')
        length = round(math.dist(a,b),3)
        if length<=0:
            raise ValueError('Coincident points')
        facts[key] = dict(value=length,unit='mm',confidence='estimated',
                          source='Rectified annotated photograph. Confirm with direct measurements.')
    return facts


def run(name,source):
    if not all(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',n) for n in (name,source)):
        raise ValueError('Use simple job names')
    folder = ROOT/'jobs'/source
    def file(key):
        p = folder/key
        if p.parent!=folder or any(x.is_symlink() for x in (p,folder,folder.parent)):
            raise ValueError('Use local regular job files')
        return p
    spec = json.loads(file('plane.json').read_text())
    image = file(spec['photo'])
    with Image.open(image) as raw:
        if raw.format not in ('JPEG','PNG') or raw.width*raw.height>24000000:
            raise ValueError('Use JPEG or PNG up to 24 megapixels')
        frame = ImageOps.exif_transpose(raw).convert('RGB')
    w,h = frame.size
    corners,size = spec['corners_px'],spec['size_mm']
    matrix = calibration(corners,size)
    if any(not (0<=x<w and 0<=y<h) for x,y in corners):
        raise ValueError('Corners outside photograph')
    facts = measure(matrix,spec['features'],size)
    buf = io.BytesIO()
    frame.save(buf,format='PNG')
    uri = base64.b64encode(buf.getvalue()).decode()
    drawing = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">',
               f'<image width="{w}" height="{h}" href="data:image/png;base64,{uri}"/>']
    def line(points,color):
        coords = ' '.join(f'{float(x):.3f},{float(y):.3f}' for x,y in points)
        drawing.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="{max(w,h)/450}"/>')
    line(corners+corners[:1],'#ffb531')
    for points in spec['features'].values():
        line(points,'#ff4962')
    evidence = {p.name:workflow.digest(p) for p in (image,file('plane.json'))}
    if 'section_mm' in spec:
        stl = file('model.stl')
        evidence['model.stl'] = workflow.digest(stl)
        section = cut(triangles(stl.read_bytes()),spec['section_mm'])
        ox,oy = spec['origin_mm']
        for shape in geo.get_parts(section):
            for ring in [shape.exterior,*shape.interiors]:
                plane = [(ox+x,oy-y) for x,y in ring.coords]
                if any(not (0<=x<=size[0] and 0<=y<=size[1]) for x,y in plane):
                    raise ValueError('CAD section extends outside calibrated rectangle')
                line([project(matrix,p) for p in plane],'#00facc')
    job = folder.with_name(name)
    workflow.init(job)
    write(job/'facts.json',facts)
    write(job/'projection.json',dict(source=source,files=evidence,mm_to_px=matrix.tolist(),estimated=True))
    (job/'overlay.svg').write_text('\n'.join(drawing+['</svg>']))
    return facts


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('source')
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
