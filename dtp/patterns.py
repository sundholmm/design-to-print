"""Parametric, synthetic interface studies. Each body has its own bed frame."""
import argparse
import json
import math
import re

import workflow
from . import cad, demo, mesh, quality
from .paths import ROOT
from .redesign import command, write

FAMILIES = {
    'enclosure': ('case','lid'),
    'slide': ('channel','runner'),
    'snap': ('hook','keeper'),
    'bracket': ('angle',),
    'adapter': ('plate',),
    'cables': ('comb',),
}
TRIALS = {
    'enclosure': 'Flip the cap and lower over the case. Verify rim clearance in both axes and finger removal.',
    'slide': 'Insert along X. Check end access, full stroke and lift-out. No vertical lock.',
    'snap': 'Deflect the hook manually to pass the keeper. Check root strain, release access and cycle life.',
    'bracket': 'Check both screw centres, driver access, root bending and layer direction.',
    'adapter': 'Check the two bolt patterns, head clearance and plate bending.',
    'cables': 'Check cable jacket clearance, bottom radius needs and touch surfaces.',
}


def pattern(part, length=60, wall=3, gap=.2, radius=0):
    if any(type(x) not in (int,float) or not a<=x<=b or round(x,3)!=x
           for x,a,b in [(length,42,150),(wall,2,4),(gap,.05,.6)]):
        raise ValueError('Use length 42–150, wall 2–4 and per-side gap 0.05–0.6 mm')
    if type(radius) not in (int,float) or (radius!=0 and (part not in ('case','lid')
            or not wall+1<=radius<=10 or round(radius,3)!=radius)):
        raise ValueError('Enclosure corner radius must be zero or wall + 1 through 10 mm')
    params = dict(L=length,wall=wall,clearance=gap)
    if radius:
        params['caseRadius'] = radius
    steps = [dict(command='parameters.add',params=dict(name=k,expression=f'{v} mm')) for k,v in params.items()]
    volumes = []
    def blank(dims,size):
        steps.append(dict(command='solid.box',params=dict(operation='new',body_name='Study',name='Stock',
                     length=dims[0],width=dims[1],height=dims[2],corner=[0,0,0])))
        volumes.append(math.prod(size))
        return size

    def pocket(origin,dims,removed):
        steps.append(dict(command='solid.box',params=dict(operation='cut',targets=['Study'],
                          name='Relief '+str(len(volumes)),corner=origin,length=dims[0],width=dims[1],height=dims[2])))
        volumes.append(volumes[-1]-removed)

    l,w,g = length,wall,gap
    if part=='case':
        size = blank(['L',32,20],[l,32,20])
        pocket(['wall','wall','wall'],['L-2*wall','32 mm-2*wall','21 mm-wall'],(l-2*w)*(32-2*w)*(20-w))
    elif part=='lid':
        size = blank(['L+2*(wall+clearance)','32 mm+2*(wall+clearance)','wall+6 mm'],
                     [l+2*(w+g),32+2*(w+g),w+6])
        pocket(['wall','wall','wall'],['L+2*clearance','32 mm+2*clearance',7],(l+2*g)*(32+2*g)*6)
    elif part=='channel':
        size = blank(['L','10 mm+2*(wall+clearance)','wall+5 mm'],[l,10+2*(w+g),w+5])
        pocket([-1,'wall','wall'],['L+2 mm','10 mm+2*clearance',6],l*(10+2*g)*5)
    elif part=='runner':
        size = blank(['L/2',10,7],[l/2,10,7])
    elif part=='hook':
        size = blank(['L',10,6],[l,10,6])
        pocket([8,'wall',-1],['L-11 mm','11 mm-wall',8],(l-11)*(10-w)*6)
        pocket(['L-3 mm','wall+1 mm',-1],[4,10,8],3*(9-w)*6)
    elif part=='keeper':
        size = blank(['L/3',14,'wall'],[l/3,14,w])
        pocket(['L/6-3 mm-clearance',4,-1],['6 mm+2*clearance','wall+2*clearance','wall+2 mm'],
               (6+2*g)*(w+2*g)*w)
    elif part in ('angle','plate'):
        h = 20 if part=='angle' else w
        size = blank(['L',28,20 if part=='angle' else 'wall'],[l,28,h])
        if part=='angle':
            pocket([-1,'wall','wall'],['L+2 mm','29 mm-wall','21 mm-wall'],l*(28-w)*(20-w))
        for x,y in ([(7,15),('L-7 mm',15)] if part=='angle' else
                    [(7,7),('L-7 mm',7),(13,21),('L-13 mm',21)]):
            steps.append(dict(command='solid.cylinder',params=dict(operation='cut',targets=['Study'],
                         name='Mount '+str(len(volumes)),base=[x,y,-1],diameter=4,height='wall+2 mm')))
            volumes.append(volumes[-1]-4*math.pi*w)
    elif part=='comb':
        size = blank(['L',16,'wall'],[l,16,w])
        for i in range(1,6):
            pocket([f'L*{i}/6-2.5 mm',6,-1],[5,11,'wall+2 mm'],50*w)
    else:
        raise ValueError('Unknown study body')
    if radius:
        outer = radius if part=='case' else radius+g+w
        for inside in (True,False):
            inset = w if inside else 0
            expr = 'caseRadius' if part=='case' else 'caseRadius+clearance+wall'
            edges = [[x,y,(size[2]+w)/2] for x in (inset,size[0]-inset) for y in (inset,size[1]-inset)]
            steps.append(dict(command='solid.fillet',params=dict(edges=edges,
                         radius=expr+('-wall' if inside else ''),name='Inner corners' if inside else 'Outer corners')))
            delta = (4-math.pi)*(outer-inset)**2*(size[2]-inset)
            volumes.append(volumes[-1]+(delta if inside else -delta))
    return dict(commands=steps),dict(size=size,volumes=volumes)


def build(job,part,params):
    workflow.init(job)
    script,expected = pattern(part,**params)
    write(job/'model.json',script)
    demo.rebuild(demo.SOLIDCRAFT,job,'model',expected)
    results = {}
    source = job/'model.sc'
    for stem,delta in [('model',0),('trial',.5 if params['length']<149.5 else -.5),('restored',0)]:
        length = round(params['length']+delta,3)
        _,target = pattern(part,**(params|dict(length=length)))
        stl = job/(stem+'.stl')
        if stem=='model':
            body = json.loads((job/'model-stages.json').read_text())[-1]
        else:
            dest = job/(stem+'.sc')
            body, = cad.bodies(json.loads(command('run',source,'--param',f'L={length} mm',
                                      '--save',dest,'--out',stl))).values()
            source = dest
        volume = target['volumes'][-1]
        data = stl.read_bytes()
        report = mesh.checked(data)
        if (report['errors'] or mesh.inspect(data,target['size'],.001,volume,volume*.002)['errors']
                or abs(body['volume_mm3']-volume)>.001 or not body['closed']
                or math.dist(body['bbox']['min'],[0]*3)>.001
                or math.dist(body['bbox']['max'],target['size'])>.001):
            raise ValueError(f'{part} volume, envelope or topology failed at {stem}')
        results[stem] = dict(body=body,mesh=report)
    if len({v['body']['faces'] for v in results.values()})!=1:
        raise ValueError('Changed topology during length trial')
    write(job/'measurements.json',results)
    for view in ('front','right','iso'):
        command('snapshot',job/'model.sc','--view',view,'--width','720','--height','480',
                '--no-grid','--no-axes','--out',job/(view+'.png'))
    return results['model']['mesh']['sha256']


def study(name,family,length=60,wall=3,gap=.2,build_cad=False,radius=0):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,40}',name):
        raise ValueError('Use a short fresh job name')
    parts = FAMILIES[family]
    params = dict(length=length,wall=wall,gap=gap,radius=radius)
    models = {part:pattern(part,**params)[1] for part in parts}
    summary = ROOT/'jobs'/name
    workflow.init(summary)
    report = dict(family=family,parameters_mm=params,parts=models,trial=TRIALS[family],
                  quality=quality.plan(f'{family} assembly with touch edges and visible front', ['fit']),
                  purpose='Synthetic design study only. No measured mating hardware.',print_ready=False)
    if family in ('enclosure','slide'):
        report.update(nominal_total_gap_mm=2*gap,travel_mm=6 if family=='enclosure' else length/2)
    if family=='snap':
        report.update(minimum_deflection_mm=max(0,1-2*gap),
                      retention='no positive overlap' if 2*gap>=1 else 'test manually')
    write(summary/'study.json',report)
    if build_cad:
        for part in parts:
            job = summary.with_name(name+'-'+part)
            models[part]['sha256'] = build(job,part,params)
            (job/'brief.md').write_text('# Synthetic '+part+' study\n\n'+TRIALS[family]+'\n')
            write(summary/'study.json',report)
        if family in ('enclosure','slide','snap'):
            from .motion import inspect
            report['motion'] = inspect(summary,report)
            write(summary/'study.json',report)
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('family',choices=FAMILIES)
    for key,default in dict(length=60,wall=3,gap=.2,radius=0).items():
        parser.add_argument('--'+key,type=float,default=default)
    parser.add_argument('--build-cad',action='store_true')
    print(json.dumps(study(**vars(parser.parse_args())),indent=2))
