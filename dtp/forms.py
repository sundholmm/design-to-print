"""Rank constant-wall case and cap forms. Keep rounded corners off the protected payload."""
import argparse
import json
import math
import re

import workflow
from .patterns import pattern,study
from .paths import ROOT
from .redesign import write


def alternatives(length,wall,gap,payload,radii,objective='touch'):
    if (len(payload)!=3 or not all(type(v) in (float,int) and 0<v<=500 for v in payload)
            or not 2<=len(radii)<=8 or len(set(radii))!=len(radii) or objective not in ('touch','material','capacity')):
        raise ValueError('Use positive payload dimensions, 2–8 distinct radii and a supported priority')
    options = []
    for r in radii:
        parts = [pattern(part,length,wall,gap,r)[1] for part in ('case','lid')]
        inner = max(0,r-wall)
        a,b,h = length-2*wall,32-2*wall,20-wall
        dx,dy = (a-payload[0])/2,(b-payload[1])/2
        # Farthest payload corner from the quarter-circle centre in its quadrant.
        intrusion = max(0,math.hypot(max(0,inner-dx),max(0,inner-dy))-inner)
        margin = min(dx,dy,h-payload[2])
        viable = margin>=0 and intrusion<=1e-8
        options.append(dict(radius_mm=r,inside_radius_mm=inner,feasible=viable,
            capacity_mm3=(a*b-(4-math.pi)*inner**2)*h,
            material_mm3=sum(p['volumes'][-1] for p in parts),corner_intrusion_mm=intrusion,
            face_margin_mm=margin,flat_front_mm=length-2*r,
            tradeoff='Rounded vertical edges shorten the flat grip and reduce internal corner space.'
                     if r else 'Full rectangular opening. Check sharp corners on touch surfaces.'))
    key = dict(touch=lambda p:-p['radius_mm'],material=lambda p:p['material_mm3'],
               capacity=lambda p:-p['capacity_mm3'])[objective]
    viable = [p for p in options if p['feasible']]
    return dict(objective=objective,options=options,selected=min(viable,key=key) if viable else None,
                print_ready=False,limits='Centred rectangular payload including allowances. Radius is a touch proxy. '
                                         'Grip, texture, seam position, lid retention and finish need samples.')


def run(name,build=False,**args):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,32}',name):
        raise ValueError('Use a short study name')
    report = alternatives(**args)
    job = ROOT/'jobs'/name
    workflow.init(job)
    write(job/'requirements.json',args)
    write(job/'options.json',report)
    if build and report['selected']:
        p = {k:args[k] for k in ('length','wall','gap')}
        result = study(name+'-pair','enclosure',**p,radius=report['selected']['radius_mm'],build_cad=True)
        report.update(motion=result['motion'],parts=result['parts'])
        write(job/'options.json',report)
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--payload',type=float,nargs=3,required=True)
    parser.add_argument('--radii',type=float,nargs='+',default=[0,5,8])
    parser.add_argument('--length',type=float,default=60)
    parser.add_argument('--wall',type=float,default=3)
    parser.add_argument('--gap',type=float,default=.2)
    parser.add_argument('--objective',choices=['touch','material','capacity'],default='touch')
    parser.add_argument('--build',action='store_true')
    print(json.dumps(run(**vars(parser.parse_args())),indent=2))
