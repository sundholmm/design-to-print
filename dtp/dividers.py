"""Measure symmetric tray dividers in a Studio plate. Never treat travel as material."""
import math

import shapely as geo

from . import layers
from .toolpaths import parse


class FootprintError(ValueError):
    """The protected bottom region does not match the first layer."""


def wider(brief, center, width, maximum):
    """Grow into spare side clearances only. Round the upper bound inward."""
    from dataclasses import replace
    cap = min(maximum, (brief.length-center)/2-brief.wall-brief.side_min)
    grid = math.floor(cap*1000+1e-8)
    target = math.ceil(max(width,brief.partition+width/2)*1000-1e-8)
    divider = min(grid,target)/1000
    if divider <= brief.partition:
        return None
    candidate = replace(brief,divider=divider)
    if any(candidate.deficits(candidate.layout(center))):
        raise ValueError('Correction would reduce a protected opening')
    return candidate


def inspect(gcode, origin, observed, settings):
    stack,_ = parse(gcode,origin[:2],review=True)
    length,depth,height = observed['mesh']['size_mm']
    floor = observed['floor_mm']
    pockets = observed['pockets_mm']
    # The independently sectioned STL supplies all four intervals. Require
    # material along the length of each divider, not just a single crossing.
    walls = [(0,pockets[0][0]),(pockets[0][2],pockets[1][0]),
             (pockets[1][2],pockets[2][0]),(pockets[2][2],length)]
    step = float(settings['layer_height'])
    first = float(settings['initial_layer_print_height'])
    width = float(settings['outer_wall_line_width'])
    if (not all(math.isfinite(x) and 0<x<=3 for x in (step,first,width))
            or abs(stack[-1].z-height)>step/2+.001 or first>floor
            or any(abs(row.z-first-i*step)>.001 for i,row in enumerate(stack))):
        raise ValueError('Require a complete uniform layer stack matching the tray height')
    if len({a['object'] for row in stack for a in row.annotations if a['object']})>1:
        raise ValueError('Ambiguous object assignment')
    base = layers.paths(stack[0],layers.MODEL)
    target = geo.box(0,0,length,depth)
    # Allow edge compensation only around the perimeter, never a missing interior.
    if (not base.buffer(.05).covers(target.buffer(-width)) or
            not target.buffer(width).covers(base)):
        raise FootprintError('First layer does not cover the expected solid bottom')
    y0,y1 = pockets[0][1]+width,pockets[0][3]-width
    if y1-y0<2*width or min(p[2]-p[0] for p in pockets)<=2*width:
        raise ValueError('Insufficient room for independent wall and opening checks')
    slots = [geo.box(x0,y0,x1,y1) for x0,x1 in walls]
    x0,x1 = pockets[0][0]+width,pockets[-1][2]-width
    slots.extend([geo.box(x0,0,x1,pockets[0][1]),geo.box(x0,pockets[0][3],x1,depth)])
    protected = geo.union_all([geo.box(x0+.05,y0,x1-.05,y1) for x0,_,x1,_ in pockets])
    records,missing = [],[]
    for number,row in enumerate(stack,1):
        if any(layers.group(r)=='support' for _,_,_,r in row.segments):
            raise ValueError('Unexpected support. Check placement before revising CAD.')
        if row.z-step/2 <= floor+.0001:
            continue
        model = [(a,b,w,meta['line']) for (a,b,w,r),meta in
                 zip(row.segments,row.annotations,strict=True) if layers.group(r) in layers.MODEL]
        if not model:
            raise ValueError('No model commands on a pocket layer')
        lines = geo.linestrings([[a,b] for a,b,w,n in model])
        if not geo.covers(target.buffer(.05),lines).all():
            raise ValueError('Model path outside the tray footprint')
        if geo.intersects(lines,protected).any():
            raise ValueError('Model path inside a protected pocket')
        intervals = []
        for i,slot in enumerate(slots):
            ids = geo.intersects(lines,slot).nonzero()[0]
            cut = geo.intersection(lines[ids],slot)
            # Project onto the wall's long axis and retain the largest missing interval.
            axis = 1 if i<4 else 0
            spans = sorted((p.bounds[axis],p.bounds[axis+2]) for p in cut if p.length>0)
            end, gap = slot.bounds[axis],0
            for lo,hi in spans:
                gap = max(gap,lo-end)
                end = max(end,hi)
            gap = max(gap,slot.bounds[axis+2]-end)
            if gap>.05:
                if i not in (1,2):
                    raise ValueError('Missing exterior wall. Inspect the source slice.')
                missing.append([number,i])
            intervals.append(dict(max_gap_mm=gap,lines=[model[j][3] for j in ids]))
        records.append(dict(layer=number,z_mm=row.z,walls=intervals))
    if not records:
        raise ValueError('No pocket layers')
    return dict(method='tray-paths-v1',intervals_mm=walls,regions_mm=[s.bounds for s in slots],max_gap_mm=.05,
                first_layer_mm2=base.area,missing=missing,observations=records,
                limits='Projected commanded centrelines. Check bonding, end anchors, surface finish and printed clearances separately.')
