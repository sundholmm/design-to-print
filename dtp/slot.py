"""A full-scale removable divider trial. One blade and one guide per private job."""
import argparse
import json
import math
import re

import workflow
from . import cad, demo, mesh, quality
from .paths import ROOT
from .redesign import command, write


def fixture(blade, gap, thickness=2):
    if not 0 <= gap <= .6 or not 1 <= thickness <= 3:
        raise ValueError('Outside the demonstration range')
    params = {'bladeSize': thickness}
    if not blade:
        params['clearance'] = gap
    steps = [dict(command='parameters.add',params=dict(name=k,expression=f'{v} mm'))
             for k,v in params.items()]
    size = [16,12,thickness] if blade else [20,12,12]
    volumes = [math.prod(size)]
    steps.append(dict(command='solid.box',params=dict(name='Blank',body_name='Coupon',
        operation='new',corner=[0,0,0],length=size[0],width=12,height='bladeSize' if blade else 12)))
    if not blade:
        steps.append(dict(command='solid.box',params=dict(name='Guide slot',operation='cut',
            targets=['Coupon'],corner=['10 mm-bladeSize/2-clearance',-1,2],
            length='bladeSize+2*clearance',width=14,height=11)))
        volumes.append(volumes[0]-120*(thickness+2*gap))
    return dict(commands=steps), dict(size=size,volumes=volumes)


def build(name, blade=False, gap=0):
    from .support import triangles, cut
    script, expected = fixture(blade,gap)
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',name):
        raise ValueError('Use a fresh simple name')
    job = ROOT/'jobs'/name
    workflow.init(job)
    write(job/'quality.json',quality.plan('Removable divider blade sliding in a vertical slot, touch rim'))
    write(job/'model.json',script)
    demo.rebuild(demo.SOLIDCRAFT,job,'model',expected)
    results = {}
    source = job/'model.sc'
    for stem,delta in [('model',0),('trial',.1),('restored',0)]:
        thickness = 2+delta if blade else 2
        offset = gap if blade else gap+delta
        _,target = fixture(blade,offset,thickness)
        if stem=='model':
            body = json.loads((job/'model-stages.json').read_text())[-1]
        else:
            param = f'bladeSize={thickness} mm' if blade else f'clearance={offset} mm'
            dest = job/(stem+'.sc')
            body, = cad.bodies(json.loads(command('run',source,'--param',param,'--save',dest,
                                                  '--out',job/(stem+'.stl')))).values()
            source = dest
        volume = target['volumes'][-1]
        data = (job/(stem+'.stl')).read_bytes()
        report = mesh.checked(data)
        if (report['errors'] or mesh.inspect(data,target['size'],.0001,volume,.001)['errors']
                or abs(body['volume_mm3']-volume)>.001 or not body['closed']
                or math.dist(body['bbox']['min'],[0]*3)>.0001
                or math.dist(body['bbox']['max'],target['size'])>.0001):
            raise ValueError('Coupon dimensions, volume or topology changed')
        result = dict(mesh=report,body=body)
        if not blade:
            tri = triangles(data)
            if abs(cut(tri,1).area-240)>.001:
                raise ValueError('Missing solid bed face')
            for z in (2.1,7,11.9):
                left,right = sorted(cut(tri,z).geoms,key=lambda p:p.bounds[0])
                edges = [left.bounds[2],right.bounds[0]]
                if math.dist(edges,[9-offset,11+offset])>.0001:
                    raise ValueError('Slot drifted during insertion sweep')
            result['slot_mm'] = edges[1]-edges[0]
        results[stem] = result
    if len({v['body']['faces'] for v in results.values()})!=1:
        raise ValueError('Topology changed during parameter trial')
    write(job/'measurements.json',results)
    write(job/'mesh.json',results['model']['mesh'])
    write(job/'requirements.json',dict(blade_mm=2,part='blade' if blade else 'guide',
                                       per_side_mm=None if blade else gap,engagement_mm=10))
    for view in ('iso','front','right','top'):
        command('snapshot',job/'model.sc','--view',view,'--width','720','--height','480',
                '--no-grid','--no-axes','--out',job/(view+'.png'))
    (job/'brief.md').write_text(f"""# {name} removable divider trial

Indoor dry desk, gravity seating and lateral guidance only. No photo or external hardware.
Print the blade flat and the guide floor down. Keep edges clean and the seam away from the slot.
Use matching material and presets on both plates. See process.json after slicing.
Stand the blade on its 12 mm edge. Slide vertically through 10 mm of travel.
Measure both parts, seating, free play and pull force after ten cycles.
Reject binding, cracking or unwanted release. No physical observation yet.

| Feature | mm | Tolerance | Source | Confidence |
|---|---:|---|---|---|
| Blade thickness | 2 | pending | demonstration | nominal |
| Per-side clearance | {'varies by guide' if blade else gap} | pending | trial | estimated |
| Guide engagement | 10 | pending | design | nominal |
""")
    review = json.loads((job/'review.json').read_text())
    review.update(revision=name,fit_plan=dict(kind='coupon',interfaces=[
        dict(name='divider',scale=1,spec='brief.md',dimensions='pending')]))
    review['design_record'] = dict(revision=name,files={
        p.name:workflow.digest(p) for p in job.iterdir() if p.name!='review.json'})
    write(job/'review.json',review)
    return job


def measure_paths(job, blade, gap, settings):
    from . import studio, layers, toolpaths
    import shapely as geo
    data = (job/'model.stl').read_bytes()
    script, target = fixture(blade,gap)
    if (json.loads((job/'model.json').read_text())!=script or
            mesh.inspect(data,target['size'],.0001,target['volumes'][-1],.001)['errors']
            or json.loads((job/'measurements.json').read_text())['model']['mesh']['sha256']
            !=workflow.digest(job/'model.stl')):
        raise ValueError('Expected the matching generated coupon')
    editable,original,project_hash = studio.archive(job/(job.name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(job.name+'.gcode.3mf'),True)
    origin = studio.geometry(editable,data)
    if original!=settings or actual!=settings or studio.geometry(sliced,data)!=origin or abs(origin[2])>.0001:
        raise ValueError('Coupon settings or placement changed')
    review = json.loads((job/'review.json').read_text())
    if (review.get('revision')!=job.name or review['fit_plan']['kind']!='coupon'
            or (review.get('sha256') and review['sha256']!=digest)
            or (review.get('sliced_file') and review['sliced_file']!=job.name+'.gcode.3mf')):
        raise ValueError('Stale or mismatched coupon review')
    if (job/'inspection.json').exists():
        from .local import context
        studio.check_receipt(json.loads((job/'inspection.json').read_text()),digest,context(ROOT))
    if (job/'result.json').exists():
        result = json.loads((job/'result.json').read_text())
        plate, = result['sliced_plates']
        if result['return_code']!=0 or int(plate['id'])!=1:
            raise ValueError('Studio did not complete plate 1')
    gcode = sliced[studio.PLATE].decode()
    lines = set(gcode.splitlines())
    for key in ('layer_height','initial_layer_print_height','outer_wall_line_width','wall_generator'):
        if f'; {key} = {settings[key]}' not in lines:
            raise ValueError('G-code setting mismatch for '+key)
    stack,_ = toolpaths.parse(gcode,origin[:2],review=True)
    if len({a['object'] for row in stack for a in row.annotations if a['object']})>1:
        raise ValueError('Expected one coupon per plate')
    if len(stack)!=(10 if blade else 60) or any(abs(row.z-i*.2)>.001 for i,row in enumerate(stack,1)):
        raise ValueError('Expected complete 0.20 mm coupon layers')
    clearances = coupon_layers(stack,target['size'],blade)
    return dict(job=job.name,sha256=digest,project_sha256=project_hash,
                layers=len(stack),per_side_mm=clearances,origin=origin)


def coupon_layers(stack, size, blade):
    """Envelope, bed face, perimeter and guide gaps of one coupon in its own frame."""
    from . import layers
    import shapely as geo
    clearances = []
    bed = geo.box(0,0,*size[:2])
    for i,row in enumerate(stack,1):
        if any(layers.group(role)=='support' for *_,role in row.segments):
            raise ValueError('Unexpected support')
        material = layers.paths(row,layers.MODEL)
        if not bed.buffer(.05).covers(material):
            raise ValueError('Paths leave the coupon envelope')
        if i==1:
            if not material.buffer(.15).covers(bed.buffer(-.5)):
                raise ValueError('Wrong bed face')
        if blade or i<=10:
            if not material.buffer(.05).covers(bed.buffer(-.25).boundary):
                raise ValueError('Missing perimeter on blade or guide base')
            continue
        clearances.append(guide_clearance(material))
    return clearances


def guide_clearance(material):
    """Minimum centred gap at the two guide walls of a 2 mm blade."""
    import shapely as geo
    left,right = sorted(geo.get_parts(material),key=lambda p:p.bounds[0])
    x,y = left.bounds[2],right.bounds[0]
    for wall,pos in [(left,x-.2),(right,y+.2)]:
        if not wall.covers(geo.LineString([(pos,.5),(pos,11.5)])):
            raise ValueError('Missing guide face')
    # The blade prints flat. Its commanded Z extent spans X after insertion.
    return round(min(9-x,y-11),5)


# A first physical trial held only at the tightest of 0.10, 0.20 and 0.30 mm.
# Start closer to contact and step by one typical FDM repeatability interval.
TARGETS = (.05,.1,.15)
PITCH = 30


def offsets(measured):
    if not math.isfinite(measured) or abs(measured)>.05:
        raise ValueError('Investigate unexpected baseline bias before correction')
    return [round(x-measured,3) for x in TARGETS]


def layout(gaps, area):
    """One row centred on the bed, widest slot on the left. Returns (index, XY origin)."""
    if not 2<=len(gaps)<=6 or len(set(gaps))!=len(gaps):
        raise ValueError('Use two to six guides with distinct clearances')
    x0,y0,x1,y1 = area
    start = (x0+x1)/2-(PITCH*(len(gaps)-1)+20)/2
    y = (y0+y1)/2-6
    if start<x0+10 or y<y0+10 or y+12>y1-10:
        raise ValueError('Guides leave the bed')
    order = sorted(range(len(gaps)),key=lambda i:-gaps[i])
    return [(i,(round(start+PITCH*n,3),round(y,3))) for n,i in enumerate(order)]


def measure_plate(job, parts, settings):
    """Check every guide of a shared slice against its own reviewed single slice."""
    from . import studio, layers, toolpaths
    import shapely as geo
    editable,original,project_hash = studio.archive(job/(job.name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(job.name+'.gcode.3mf'),True)
    if original!=settings or actual!=settings:
        raise ValueError('Plate settings changed')
    result = json.loads((job/'result.json').read_text())
    plate, = result['sliced_plates']
    placed = {o['name']:[o['bbox'][k] for k in ('x','y','z','width','depth','height')]
              for o in plate['objects']}
    expected = {name+'.stl':[*spot,0,20,12,12] for name,_,spot in parts}
    if (result['return_code']!=0 or int(plate['id'])!=1 or placed.keys()!=expected.keys()
            or any(math.dist(placed[k],expected[k])>.001 for k in expected)):
        raise ValueError('Studio placed different objects')
    gcode = sliced[studio.PLATE].decode()
    lines = set(gcode.splitlines())
    for key in ('layer_height','initial_layer_print_height','outer_wall_line_width','wall_generator'):
        if f'; {key} = {settings[key]}' not in lines:
            raise ValueError('G-code setting mismatch for '+key)
    stack,terminal = toolpaths.parse(gcode,(0,0),review=True)
    if len(stack)!=60 or any(abs(row.z-i*.2)>.001 for i,row in enumerate(stack,1)):
        raise ValueError('Expected complete 0.20 mm coupon layers')
    rows,used = [],0
    for name,gap,(x,y) in parts:
        window = geo.box(x-2,y-2,x+22,y+14)
        own,ids = [],set()
        for row in stack:
            layer = toolpaths.Layer(row.z)
            for (a,b,width,role),note in zip(row.segments,row.annotations):
                if layers.group(role) in layers.MODEL|{'support'} and window.covers(geo.LineString([a,b])):
                    layer.segments.append(((a[0]-x,a[1]-y),(b[0]-x,b[1]-y),width,role))
                    ids.add(note['object'])
            used += len(layer.segments)
            own.append(layer)
        if len(ids)!=1:
            raise ValueError('Guide paths mix objects')
        clearances = coupon_layers(own,[20,12,12],False)
        single = job.parent/name
        code = studio.archive(single/(name+'.gcode.3mf'),True)[0][studio.PLATE].decode()
        origin = json.loads((single/'trial-paths.json').read_text())['origin']
        reference,_ = toolpaths.parse(code,origin[:2],review=True)
        drift = max(layers.paths(a,layers.MODEL).symmetric_difference(layers.paths(b,layers.MODEL)).area
                    for a,b in zip(own,reference))
        if drift>.05 or math.dist([min(clearances),max(clearances)],[gap,gap])>.005:
            raise ValueError('Shared plate paths differ from the single review of '+name)
        rows.append(dict(part=name,slot_mm=round(2+2*gap,3),per_side_mm=gap,origin=[x,y,0],
                         gcode_object=ids.pop(),minimum_mm=min(clearances),maximum_mm=max(clearances),
                         layer_difference_mm2=round(drift,5),
                         single_sha256=workflow.digest(single/(name+'.gcode.3mf'))))
    total = sum(1 for row in stack for *_,role in row.segments
                if layers.group(role) in layers.MODEL|{'support'})
    if used!=total or len({r['gcode_object'] for r in rows})!=len(rows):
        raise ValueError('Paths outside the planned guides')
    seconds = plate['total_predication']
    return dict(job=job.name,sha256=digest,project_sha256=project_hash,layers=60,
                terminal=terminal,objects=rows,seconds=round(seconds),
                grams=round(sum(f['total_used_g'] for f in plate['filaments']),2))


def plate(name, guides):
    """Slice already reviewed guides together. One startup cycle, one fresh plate review."""
    from . import studio, repair
    if not all(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',n) for n in (name,*guides)):
        raise ValueError('Use short private study names')
    jobs = ROOT/'jobs'
    rows = []
    for guide in guides:
        folder = jobs/guide
        if jobs.is_symlink() or folder.is_symlink() or any(f.is_symlink() for f in folder.iterdir()):
            raise ValueError('Use local regular files')
        need = json.loads((folder/'requirements.json').read_text())
        if need.get('part')!='guide':
            raise ValueError('Reuse the printed blade. Plates take guides only')
        template,settings,_ = studio.archive(folder/(guide+'.3mf'),False)
        single = measure_paths(folder,False,need['per_side_mm'],settings)
        write(folder/'trial-paths.json',single)
        rows.append(dict(job=guide,gap=need['per_side_mm'],template=template,settings=settings,
                         seconds=json.loads((folder/'result.json').read_text())
                         ['sliced_plates'][0]['total_predication']))
    settings = rows[0]['settings']
    if any(r['settings']!=settings for r in rows):
        raise ValueError('Guides need identical settings')
    _,installed = repair.check_profile(settings)
    corners = [tuple(map(float,p.split('x'))) for p in settings['printable_area']]
    area = [f(c[i] for c in corners) for f in (min,max) for i in (0,1)]
    spots = [(rows[i],spot) for i,spot in layout([r['gap'] for r in rows],area)]
    job = jobs/name
    workflow.init(job)
    for row,_ in spots:
        (job/(row['job']+'.stl')).write_bytes((jobs/row['job']/'model.stl').read_bytes())
    write(job/'installed.json',installed)
    files = studio.combine([r['template'] for r,_ in spots],[r['job']+'.stl' for r,_ in spots],
                           [spot for _,spot in spots])
    studio.slice_project(job,files,settings)
    result = measure_plate(job,[(r['job'],r['gap'],spot) for r,spot in spots],settings)
    result['separate_seconds'] = round(sum(r['seconds'] for r in rows))
    write(job/'plate.json',result)
    table = '\n'.join(f"| {n} from the left | {o['part']} | {o['slot_mm']} | {o['origin'][0]:g} |"
                      for n,o in enumerate(result['objects'],1))
    (job/'brief.md').write_text(f"""# {name} shared guide plate

Guides for the same printed blade, one startup cycle. Widest slot on the left seen from the front.
The guides look identical. Mark each on removal before mixing. No physical observation yet.
A zero-clearance guide needs an explicit choice before printing.

| Position | Guide | Slot mm | Bed X mm |
|---|---|---:|---:|
{table}
""")
    review = json.loads((job/'review.json').read_text())
    review.update(revision=name,plate=1,sliced_file=name+'.gcode.3mf',sha256=result['sha256'],
        fit_plan=dict(kind='coupon',interfaces=[dict(name=o['part'],scale=1,spec='brief.md',
                      dimensions='pending') for o in result['objects']]),
        limitations=['Shared plate. Earlier single-guide approvals do not carry over.',
                     'Review slice.log, Studio Preview, first layer, seams and physical fit.'])
    write(job/'review.json',review)
    return result


def correct(name,source):
    from . import studio, repair
    if not all(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,40}',n) for n in (name,source)):
        raise ValueError('Use short private study names')
    jobs = ROOT/'jobs'
    blade,guide = [jobs/(source+s) for s in ('-blade','-guide')]
    if jobs.is_symlink() or any(p.is_symlink() or any(f.is_symlink() for f in p.iterdir())
                                for p in (blade,guide)):
        raise ValueError('Use local regular files')
    template,settings,template_hash = studio.archive(guide/(guide.name+'.3mf'),False)
    _,installed = repair.check_profile(settings)
    if settings['layer_height']!='0.2' or settings['initial_layer_print_height']!='0.2':
        raise ValueError('Use constant 0.20 mm layers')
    original = (guide/'model.stl').read_bytes()
    base = measure_paths(guide,False,0,settings)
    if base['project_sha256']!=template_hash:
        raise ValueError('Guide project changed during review')
    result = dict(blade=measure_paths(blade,True,0,settings),baseline=base,trials=[],
                  print_ready=False,physical_retention='pending')
    summary = jobs/name
    workflow.init(summary)
    write(summary/'result.json',result)
    minimum = min(base['per_side_mm'])
    for i,gap in enumerate(offsets(minimum),1):
        job = build(f'{name}-r{i}',gap=gap)
        write(job/'installed.json',installed)
        revised = studio.remesh(template,original,(job/'model.stl').read_bytes())
        studio.slice_project(job,revised,settings)
        outcome = measure_paths(job,False,gap,settings)
        observed = min(outcome['per_side_mm'])
        if (outcome['origin']!=base['origin'] or observed<=minimum
                or abs(observed-TARGETS[i-1])>.005):
            raise ValueError('Guide correction did not track the target')
        review = repair.read(job/'review.json')
        review.update(plate=1,sliced_file=job.name+'.gcode.3mf',sha256=outcome['sha256'],
                      limitations=['Review Studio diagnostics, inspect the slice and test the fit physically.'])
        write(job/'review.json',review)
        outcome.update(nominal_mm=gap,minimum_mm=observed)
        result['trials'].append(outcome)
        write(summary/'result.json',result)
    for row in [base,result['blade'],*result['trials']]:
        folder = jobs/row['job']
        for suffix,field in [('.3mf','project_sha256'),('.gcode.3mf','sha256')]:
            if workflow.digest(folder/(folder.name+suffix))!=row[field]:
                raise ValueError('Project or slice changed during study')
    result['target_trial'] = result['trials'][1]['job']
    write(summary/'result.json',result)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('--correct',metavar='SOURCE')
    parser.add_argument('--plate',metavar='GUIDE',nargs='+',help='slice reviewed guide jobs together')
    args = parser.parse_args()
    if args.plate:
        done = plate(args.name,args.plate)
        print(f"{done['seconds']} s shared, {done['separate_seconds']} s separately")
        for row in done['objects']:
            print(row['part'],row['slot_mm'],'mm at X',row['origin'][0])
    elif args.correct:
        print(correct(args.name,args.correct)['target_trial'])
    else:
        print(build(args.name+'-blade',True))
        print(build(args.name+'-guide'))
