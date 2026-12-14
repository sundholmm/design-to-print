"""Combine compatible single-object Studio jobs with distinct object processes, offline."""
import argparse
import json
import math
from pathlib import Path
import re
from xml.etree import ElementTree as ET

import shapely as geo
from shapely.affinity import translate

import workflow
from . import layers,mesh,profiles,studio,toolpaths,path_view
from .paths import ROOT, write
from .support import triangles,cut

CONFIG = 'Metadata/model_settings.config'
FIELDS = {
    'layer_height': r'0\.\d{1,3}',
    'wall_loops': r'[1-9]|1[0-2]',
    'top_shell_layers': r'[1-9]|1\d|20',
    'bottom_shell_layers': r'[1-9]|1\d|20',
    'sparse_infill_density': r'(?:0|[1-9]\d?|100)%',
    'sparse_infill_pattern': r'grid|gyroid|rectilinear|cubic',
    'seam_position': r'aligned|back|nearest|random',
    'ironing_type': r'no ironing|top|topmost',
}


def overrides(values,nozzle):
    if not isinstance(values,dict) or set(values)-FIELDS.keys():
        raise ValueError('Only supported object settings may vary. Separate incompatible processes.')
    result = {}
    for key,v in values.items():
        if not re.fullmatch(FIELDS[key],str(v)):
            raise ValueError('Unsupported object value for '+key)
        if key=='layer_height' and not .2*nozzle<=float(v)+1e-8<=.8*nozzle+1e-7:
            raise ValueError('Layer height outside study limits for nozzle')
        result[key] = str(v)
    return result


def arrange(items,settings):
    points = [tuple(map(float,p.split('x'))) for p in settings['printable_area']]
    bed = geo.Polygon(points)
    if not bed.is_valid or not bed.equals(bed.envelope) or settings.get('bed_exclude_area'):
        raise ValueError('Use a rectangular bed without exclusion regions')
    left,bottom,right,top = bed.bounds
    rows = [[]]
    width = 0
    for part in sorted(items,key=lambda p:-p['size'][1]):
        w,d,h = part['size']
        if w>right-left-20 or h>float(settings['printable_height']):
            raise ValueError('Part exceeds usable bed')
        if width+w>right-left-20:
            rows.append([])
            width = 0
        rows[-1].append(part)
        width += w+10
    depth = sum(row[0]['size'][1]+10 for row in rows)-10
    if depth>top-bottom-20:
        raise ValueError('Layout exceeds usable bed. Compare separate plates.')
    y = (bottom+top-depth)/2
    for row in rows:
        x = (left+right-sum(p['size'][0]+10 for p in row)+10)/2
        for p in row:
            p['xy'] = [round(x,3),round(y,3)]
            x += p['size'][0]+10
        y += row[0]['size'][1]+10


def configure(files,items):
    config = ET.fromstring(files[CONFIG])
    for obj,p in zip(config.findall('object'),items,strict=True):
        if any(m.get('key') not in ('name','extruder',None) for m in obj.findall('metadata')):
            raise ValueError('Resolve pre-existing object overrides first')
        part, = obj.findall('part')
        if part.get('subtype')!='normal_part' or any(m.get('key') not in
                ('name','matrix','source_file','source_object_id','source_volume_id',
                 'source_offset_x','source_offset_y','source_offset_z') for m in part.findall('metadata')):
            raise ValueError('Expected a plain part without modifiers')
        for key,value in p['overrides'].items():
            obj.insert(1,ET.Element('metadata',key=key,value=value))
    return files|{CONFIG:ET.tostring(config,encoding='utf-8',xml_declaration=True)}


def verify_objects(files,items,job):
    config = ET.fromstring(files[CONFIG])
    doc = ET.fromstring(files['3D/3dmodel.model'])
    plate, = config.findall('plate')
    if not len(items)==len(config.findall('object'))==len(plate.findall('model_instance'))==len(doc.findall('.//{*}item')):
        raise ValueError('Unexpected object count')
    def fields(node):
        pairs = [(m.get('key'),m.get('value')) for m in node.findall('metadata') if m.get('key')]
        if len(dict(pairs))!=len(pairs):
            raise ValueError('Duplicate override')
        return dict(pairs)
    instances = {fields(m)['object_id']:fields(m)['identify_id'] for m in plate.findall('model_instance')}
    for i,p in enumerate(items):
        oid = str(2*i+2)
        obj, = config.findall(f'object[@id="{oid}"]')
        values = fields(obj)
        if (values!={'name':p['name']+'.stl','extruder':'1',**p['overrides']}
                or instances[oid]!=str(15+i)):
            raise ValueError('Changed object identity or overrides')
        # Isolate one instance for the same triangle and translation check as a single project.
        build, = doc.findall(f'.//{{*}}item[@objectid="{oid}"]')
        component, = doc.findall(f'.//{{*}}object[@id="{oid}"]//{{*}}component')
        single = ET.Element('model',unit=doc.get('unit','millimeter'))
        single.extend([build,component])
        isolated = files|{'3D/3dmodel.model':ET.tostring(single),
                          CONFIG:b'<config><plate><model_instance/></plate></config>'}
        stl = job/(p['name']+'.stl')
        if workflow.digest(stl)!=p['mesh_sha256']:
            raise ValueError('Source mesh changed')
        origin = studio.geometry(isolated,stl.read_bytes())
        if math.dist(origin,(*p['origin'],0))>.001:
            raise ValueError('Changed part transform')


def inspect_paths(stack,items,settings,job):
    groups = {str(15+i):[] for i in range(len(items))}
    for layer in stack:
        current = {}
        for seg,note in zip(layer.segments,layer.annotations,strict=True):
            key = note['object']
            if key not in groups or layers.group(seg[3]) not in layers.MODEL:
                raise ValueError('Unassigned, support or auxiliary paths require separate review')
            current.setdefault(key,toolpaths.Layer(layer.z)).segments.append(seg)
        for key,row in current.items():
            groups[key].append(row)
    samples = set()
    for p,(key,rows) in zip(items,groups.items(),strict=True):
        settings_i = settings|p['overrides']
        first = float(settings['initial_layer_print_height'])
        step = float(settings_i['layer_height'])
        if (len(rows)<2 or abs(rows[-1].z-p['size'][2])>step/2+.001 or
                any(abs(r.z-first-j*step)>.001 for j,r in enumerate(rows))):
            raise ValueError('Incomplete object layer sequence for '+p['name'])
        x,y = p['xy']
        w,d,_ = p['size']
        for row in rows:
            for a,b,width,role in row.segments:
                if any(not (x-1<=u<=x+w+1 and y-1<=v<=y+d+1) for u,v in (a,b)):
                    raise ValueError('Extrusion outside assigned object')
        ironing = sum(role=='Ironing' for row in rows for *_,role in row.segments)
        if bool(ironing)!=(settings_i['ironing_type']!='no ironing'):
            raise ValueError('Ironing paths disagree for '+p['name'])
        samples.update(r.z for r in (rows[0],rows[1],rows[len(rows)//2],rows[-1]))
        samples.update(r.z for r in rows if any(seg[3]=='Ironing' for seg in r.segments))
        # A plain cross-section on the second layer can witness both exterior wall stacks.
        walls = sorted((u,role) for u,_,role in toolpaths.crossings(rows[1].segments,y+d/2)
                       if role in ('Outer wall','Inner wall'))
        n = int(settings_i['wall_loops'])
        witness = ([r for u,r in walls]==['Outer wall']+['Inner wall']*(2*n-2)+['Outer wall']
                   and all(0<b[0]-a[0]<1.5*float(settings['nozzle_diameter'][0])
                           for side in (walls[:n],walls[n:]) for a,b in zip(side,side[1:])))
        tri = triangles((job/(p['name']+'.stl')).read_bytes())
        target = translate(cut(tri,first/2),*p['origin'])
        footprint = layers.paths(rows[0],layers.MODEL)
        p.update(object_id=key,layer_count=len(rows),first_mm=first,step_mm=step,last_mm=rows[-1].z,
                 ironing_segments=ironing,wall_probe_y=y+d/2,wall_crossings=walls,
                 wall_count_supported=witness,first_layer=layers.differences(target,footprint,.05),
                 rectangular_base=layers.rectangular_base(target,rows[0],settings_i,.05))


    return samples


def view(stack,samples,job,digest):
    selected = []
    for i,layer in enumerate(stack,1):
        if layer.z not in samples:
            continue
        paths = [dict(a=a,b=b,width_mm=w,role=r,group='ironing' if r=='Ironing' else layers.group(r),
                      start=note['start']) for (a,b,w,r),note in zip(layer.segments,layer.annotations,strict=True)]
        selected.append(dict(layer=i,z_mm=layer.z,paths=paths))
    data = dict(job=job.name,files={job.name+'.gcode.3mf':digest},layers=selected)
    (job/'paths.html').write_text(path_view.render(data))


def run(name,objects,prepare_only=False):
    if not isinstance(objects,dict) or not 2<=len(objects)<=16 or name in objects or not all(
            re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',k) for k in (name,*objects)):
        raise ValueError('Choose a fresh name and 2–16 distinct source jobs')
    if not prepare_only:
        studio.require_graphics()
    items,templates,positions = [],[],[]
    job = ROOT/'jobs'/name
    for source,values in objects.items():
        path = layers.source_path(source,'model.stl')
        project = path.with_name(source+'.3mf')
        if project.is_symlink():
            raise ValueError('Use a regular project')
        files,s,digest = studio.archive(project,False)
        if not items:
            settings = s
            profile,installed = profiles.check_project(settings)
            if (s['print_sequence']!='by layer' or len(s['filament_settings_id'])!=1
                    or s.get('enable_arc_fitting')!='0'):
                raise ValueError('Use one filament, by layer, linear paths')
        if set(s)!=set(settings) or any(v!=settings[k] for k,v in s.items() if k not in FIELDS):
            raise ValueError('Shared settings differ. Separate incompatible jobs.')
        delta = {k:v for k,v in s.items() if v!=settings[k]}
        changes = overrides(delta|overrides(values,profile['nozzle_mm']),profile['nozzle_mm'])
        data = path.read_bytes()
        info = mesh.checked(data)
        if info['errors'] or abs(info['min_mm'][2])>.0001:
            raise ValueError('Use a checked upright mesh on Z=0')
        actual = studio.geometry(files,data)
        doc = ET.fromstring(files['3D/3dmodel.model'])
        item, = doc.findall('.//{*}item')
        shift = list(map(float,item.get('transform').split()))[9:11]
        offset = [actual[i]-shift[i] for i in range(2)]
        items.append(dict(name=source,overrides=changes,size=info['size_mm'],low=info['min_mm'][:2],
                          offset=offset,mesh_sha256=info['sha256'],source_sha256=digest))
        templates.append(files|{studio.SETTINGS:templates[0][studio.SETTINGS]} if templates else files)
    arrange(items,settings)
    for p in items:
        p['origin'] = [v-lo for v,lo in zip(p['xy'],p['low'])]
        positions.append([v-o for v,o in zip(p['origin'],p['offset'])])
    files = configure(studio.combine(templates,[p['name']+'.stl' for p in items],positions),items)
    workflow.init(job)
    for p in items:
        (job/(p['name']+'.stl')).write_bytes(layers.source_path(p['name'],'model.stl').read_bytes())
    verify_objects(files,items,job)
    write(job/'installed.json',installed)
    write(job/'plan.json',items)
    if prepare_only:
        project = studio.write_project(job,files,settings)
        return dict(job=name,objects=items,project_sha256=workflow.digest(project),
                    status='prepared',pending=['Studio slicing and combined path review'],print_ready=False)
    studio.slice_project(job,files,settings)
    editable,original,project_hash = studio.archive(job/(name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(name+'.gcode.3mf'),True)
    if original!=settings or actual!=settings or profiles.check_project(settings)!=(profile,installed):
        raise ValueError('Changed plate process or profile')
    for archive in (editable,sliced):
        verify_objects(archive,items,job)
    result = json.loads((job/'result.json').read_text())
    plate, = result['sliced_plates']
    placed = {o['name']:[o['bbox'][k] for k in ('x','y','z','width','depth','height')] for o in plate['objects']}
    if (result['return_code'] or int(plate['id'])!=1 or len(placed)!=len(items) or len(plate['objects'])!=len(items)
            or any(math.dist(placed[p['name']+'.stl'],[*p['xy'],0,*p['size']])>.001 for p in items)):
        raise ValueError('Studio object placement mismatch')
    code = sliced[studio.PLATE].decode()
    stack,terminal = toolpaths.parse(code,(0,0),review=True)
    samples = inspect_paths(stack,items,settings,job)
    view(stack,samples,job,digest)
    report = dict(job=name,objects=items,sha256=digest,project_sha256=project_hash,
                  seconds=plate['total_predication'],grams=sum(f['total_used_g'] for f in plate['filaments']),
                  terminal=terminal,studio_warning=bool(plate['warning_message']),print_ready=False,
                  pending=['Review Studio diagnostics, first layers, seams, shell and infill paths, fit and AMS mapping.',
                           'Inspect this exact combined slice. Single approvals do not transfer.'])
    report['files'] = {key:workflow.digest(job/key) for key in
        ('plan.json','installed.json','paths.html','slice.log','result.json',name+'.3mf',*[p['name']+'.stl' for p in items])}
    for p in items:
        if not p['wall_count_supported']:
            report['pending'].append(p['name']+' wall count inconclusive or different. Inspect wall paths.')
    write(job/'plate.json',report)
    review = json.loads((job/'review.json').read_text())
    review.update(revision=name,plate=1,sliced_file=name+'.gcode.3mf',sha256=digest,
                  mixed_report=workflow.digest(job/'plate.json'),limitations=report['pending'])
    write(job/'review.json',review)
    return report


def replay(name):
    """Read-only archive validation. Never launch Studio or update existing evidence."""
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',name):
        raise ValueError('Use a local job name')
    job = ROOT/'jobs'/name
    if job.parent.is_symlink() or job.is_symlink() or any(p.is_symlink() for p in job.iterdir()):
        raise ValueError('Expected regular job files')
    review = json.loads((job/'review.json').read_text())
    report = json.loads((job/'plate.json').read_text())
    if (review['mixed_report']!=workflow.digest(job/'plate.json') or report['job']!=name
            or any(Path(k).name!=k or workflow.digest(job/k)!=v for k,v in report['files'].items())):
        raise ValueError('Changed mixed plate evidence')
    items = json.loads((job/'plan.json').read_text())
    if any(not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',p['name']) for p in items):
        raise ValueError('Unexpected object name')
    editable,settings,project_hash = studio.archive(job/(name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(name+'.gcode.3mf'),True)
    if (actual!=settings or digest!=report['sha256'] or digest!=review['sha256']
            or project_hash!=report['project_sha256']):
        raise ValueError('Changed archive or settings')
    for files in (editable,sliced):
        verify_objects(files,items,job)
    stack,_ = toolpaths.parse(sliced[studio.PLATE].decode(),(0,0),review=True)
    inspect_paths(stack,items,settings,job)
    if json.loads(json.dumps(items,allow_nan=False))!=report['objects']:
        raise ValueError('Replayed paths disagree with plate report')
    return report


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('file',type=Path,nargs='?')
    parser.add_argument('--objects',type=json.loads)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--prepare-only',action='store_true')
    modes.add_argument('--replay',action='store_true')
    args = parser.parse_args()
    if args.replay:
        if args.file or args.objects is not None:
            parser.error('Replay takes only the saved job name')
        result = replay(args.name)
    else:
        if bool(args.file)==(args.objects is not None):
            parser.error('Supply exactly one object mapping')
        result = run(args.name,json.loads(args.file.read_text()) if args.file else args.objects,args.prepare_only)
    print(json.dumps(result,indent=2))
