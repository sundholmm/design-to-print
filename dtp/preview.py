"""Planar STL comparisons. No slicing, G-code interpretation or print prediction."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import tempfile

import shapely as geo
from PIL import Image, ImageDraw, ImageFont

from .mesh import FACET
from .quality import section_review


def section(data, z):
    count = int.from_bytes(data[80:84], 'little')
    if not math.isfinite(z) or not count or len(data) != 84 + count * FACET.size:
        raise ValueError('Expected binary STL and finite section height')
    lines = []
    for row in FACET.iter_unpack(memoryview(data)[84:]):
        a, b, c = row[3:6], row[6:9], row[9:12]
        if not all(map(math.isfinite, row)):
            raise ValueError('Nonfinite coordinate')
        if z in (a[2], b[2], c[2]):
            raise ValueError('Section touches mesh vertices. Move Z slightly within the layer.')
        points = []
        for u, v in ((a,b), (b,c), (c,a)):
            if u[2] > v[2]:
                u, v = v, u
            if u[2] < z < v[2]:
                t = (z-u[2])/(v[2]-u[2])
                points.append(tuple(u[i] + t*(v[i]-u[i]) for i in (0,1)))
        if points:
            lines.append(points)
    if not lines:
        raise ValueError('No material at this height')
    segments = geo.MultiLineString(lines)
    _, cuts, dangles, invalid = geo.polygonize_full(geo.get_parts(segments))
    if any(not g.is_empty for g in (cuts, dangles, invalid)) or not segments.is_simple:
        raise ValueError('Section has open or crossing contours')
    area = geo.build_area(segments)
    if area.is_empty or not area.is_valid:
        raise ValueError('Invalid section')
    return area


def compare(area, offset, width):
    if not (math.isfinite(offset) and math.isfinite(width) and width > 0):
        raise ValueError('Use finite offsets and positive line widths')
    shape = area.buffer(offset, quad_segs=24) if offset else area
    if shape.is_empty:
        raise ValueError('Offset removes all geometry')
    radius = width/2
    coverage = shape.buffer(-radius, quad_segs=24).buffer(radius, quad_segs=24).intersection(shape)
    risk = shape.difference(coverage)
    stats = dict(offset_mm=offset, line_mm=width, area_mm2=shape.area,
                 uncovered_mm2=risk.area, holes=sum(len(p.interiors) for p in geo.get_parts(shape)),
                 components=len(geo.get_parts(shape)))
    return shape, coverage, stats


def font(size, bold=False):
    for path in ('/System/Library/Fonts/Supplemental/Arial' + (' Bold' if bold else '') + '.ttf',
                 'DejaVuSans' + ('-Bold' if bold else '') + '.ttf'):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def render(rows, bounds, z):
    x0, y0, x1, y1 = bounds
    scale = min(825/(x1-x0), 242/(y1-y0))
    h = max(174, round((y1-y0)*scale)+42)
    ink, muted, red, ivory = '#102934', '#48636b', '#ed6146', '#e3f2ef'
    image = Image.new('RGB', (1200, 144+h*len(rows)+62), '#f4f6f3')
    draw = ImageDraw.Draw(image)
    draw.text((34,20), 'Detail comparison', font=font(36,True), fill=ink)
    draw.text((35,73), f'XY section at Z = {z:g} mm    /    Same scale in every row', font=font(20), fill=muted)
    for x, color, label in [(720,ink,'Fits line width'),(942,red,'At risk of loss')]:
        draw.ellipse((x,40,x+17,57),fill=color)
        draw.text((x+25,36),label,font=font(20),fill=ink)
    draw.text((35,109),'OUTLINE  /  LINE WIDTH',font=font(15,True),fill=muted)
    draw.text((304,109),f'SECTION     {x1-x0:.2f} × {y1-y0:.2f} mm',font=font(15,True),fill=muted)
    for i, (shape, coverage, s) in enumerate(rows):
        y = 144+i*h
        draw.line((34,y,1166,y),fill='#c5d2cd')
        label = 'Original' if not s['offset_mm'] else f"{s['offset_mm']:+.2f} mm offset"
        draw.text((34,y+h//2-67),label,font=font(23,True),fill=ink)
        draw.text((34,y+h//2-33),f"{s['line_mm']:.2f} mm line",font=font(21),fill=muted)
        draw.text((34,y+h//2+6),f"{s['holes']} holes   /   {s['area_mm2']:.2f} mm²",font=font(18),fill=muted)
        draw.text((34,y+h//2+37),f"{100*s['uncovered_mm2']/s['area_mm2']:.2f}% at risk",font=font(20,True),fill='#b53823')
        draw.rounded_rectangle((304,y+8,1166,y+h-8),radius=12,fill=ivory)
        def xy(ring):
            return [(round(3*(431+(x-(x0+x1)/2)*scale)),round(3*(h/2-(v-(y0+y1)/2)*scale)))
                    for x,v in ring.coords]
        for geometry, colour in ((shape,red), (coverage,ink)):
            mask = Image.new('L',(862*3,h*3))
            pen = ImageDraw.Draw(mask)
            for polygon in sorted(geo.get_parts(geometry),key=lambda p:p.envelope.area, reverse=True):
                if polygon.geom_type != 'Polygon' or polygon.is_empty:
                    continue
                pen.polygon(xy(polygon.exterior),255)
                for ring in polygon.interiors:
                    pen.polygon(xy(ring),0)
            image.paste(colour,(304,y,1166,y+h),mask.resize((862,h),Image.Resampling.LANCZOS))
    draw.text((34,image.height-45),'Geometric estimate using a circular line footprint. Actual toolpaths and printed results may differ.',
              font=font(19),fill=muted)
    return image


def generate(path, z, variants, window=None):
    if not 1 <= len(variants) <= 8:
        raise ValueError('Supply one to eight comparisons')
    data = path.read_bytes()
    area = section(data,z)
    if window:
        x0,y0,x1,y1 = window
        if not all(map(math.isfinite, window)) or x0 >= x1 or y0 >= y1:
            raise ValueError('Use xmin ymin xmax ymax')
        region = geo.box(*window)
        parts = [p for p in geo.get_parts(area) if region.contains(p)]
        if not parts:
            raise ValueError('Window must fully enclose one or more section components')
        area = geo.union_all(parts)
    rows = [compare(area, *pair) for pair in variants]
    bounds = geo.union_all([row[0].envelope for row in rows] + [area.envelope]).bounds
    report = dict(sha256=hashlib.sha256(data).hexdigest(), z_mm=z, window_mm=window,
                  method='circular opening, geometric estimate only', rows=[row[2] for row in rows])
    parts = geo.get_parts(area)
    report['quality'] = section_review(len(parts), sum(len(p.interiors) for p in parts), report['rows'])
    out = Path(tempfile.mkdtemp(prefix='preview-',dir=path.parent))
    render(rows,bounds,z).save(out/'comparison.png')
    (out/'comparison.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--z', type=float, required=True)
    parser.add_argument('--window', nargs=4, type=float, metavar=('XMIN','YMIN','XMAX','YMAX'))
    parser.add_argument('--variant', type=float, nargs=2, action='append', required=True,
                        metavar=('OFFSET_MM','LINE_MM'))
    args = parser.parse_args()
    try:
        path = args.file.resolve(strict=True)
        from .paths import ROOT
        jobs = ROOT / 'jobs'
        if not path.is_relative_to(jobs) or path.suffix.lower() != '.stl':
            raise ValueError('Use an STL in a private job')
        print(generate(path,args.z,args.variant,args.window))
    except (OSError, ValueError, geo.errors.GEOSException) as exc:
        parser.error(str(exc))
