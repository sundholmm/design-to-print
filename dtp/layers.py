"""Offline selected-plate review of commanded lines against an intended upright STL."""
import argparse
import json
import math
from pathlib import Path
import re
import tempfile
import zipfile

from PIL import Image, ImageDraw
import shapely as geo
from shapely.affinity import translate

import workflow
from . import mesh, profiles, quality, studio, drying
from .local import context
from .paths import ROOT
from .preview import font
from .screen import source_path
from .support import cut, triangles
from .toolpaths import parse, AUX


def read(path,plate=None):
    with zipfile.ZipFile(path) as archive:
        if (len(set(archive.namelist()))!=len(archive.infolist())
                or sum(m.file_size for m in archive.infolist())>256*1024**2):
            raise ValueError('Duplicate members or project exceeds 256 MiB')
        settings = json.loads(archive.read(studio.SETTINGS))
        if plate is None:
            if any(n.lower().endswith('.gcode') for n in archive.namelist()):
                raise ValueError('Expected unsliced project')
            return settings
        if type(plate)!=int or plate<1:
            raise ValueError('Use one-based plate numbers')
        member = f'Metadata/plate_{plate}.gcode'
        with archive.open(member) as stream:
            lines = []
            while line := stream.readline(65537):
                if len(line)>65536 or b'\x00' in line:
                    raise ValueError('Invalid G-code line')
                lines.append(line)
    return settings,b''.join(lines).decode()


def group(role):
    if role.startswith('Support'):
        return 'support'
    if role in AUX:
        return 'auxiliary'
    if 'Bridge' in role:
        return 'bridge'
    if role=='Top surface':
        return 'roof'
    return 'model'


def paths(layer,kinds):
    segments = [(a,b,w) for a,b,w,r in layer.segments if group(r) in kinds]
    if not segments:
        return geo.Polygon()
    if len(segments)>100000:
        raise ValueError('Layer exceeds footprint budget')
    return geo.union_all(geo.buffer(geo.multilinestrings([[a,b] for a,b,w in segments]).geoms,
                                    [w/2 for a,b,w in segments],quad_segs=4))


MODEL = {'model','bridge','roof'}


def spans(layer,below,allowance):
    """Classify unsupported intervals along the actual commanded direction."""
    expanded = below.buffer(allowance) if allowance else below
    geo.prepare(expanded)
    for (a,b,w,role),info in zip(layer.segments,layer.annotations,strict=True):
        if group(role) not in MODEL:
            continue
        line = geo.LineString([a,b])
        if expanded.covers(line):
            continue
        for part in geo.get_parts(line.difference(expanded)):
            if part.length<=1e-6:
                continue
            ends = list(part.coords)
            anchors = sum(line.project(geo.Point(p))>1e-6 and
                          line.project(geo.Point(p))<line.length-1e-6 for p in (ends[0],ends[-1]))
            yield dict(line=info['line'],role=role,ends_mm=ends,length_mm=part.length,
                       kind=['unanchored','one_end','two_ends'][anchors],
                       direction_deg=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0]))%180)


def differences(expected,actual,allowance):
    missing = expected.difference(actual.buffer(allowance))
    excess = actual.difference(expected.buffer(allowance))
    return dict(missing_mm2=missing.area,excess_mm2=excess.area,
                missing_bounds=None if missing.is_empty else missing.bounds,
                excess_bounds=None if excess.is_empty else excess.bounds)


def rectangular_base(target, layer, settings, allowance):
    """Explain edge compensation separately from unaccounted footprint differences."""
    if not target.equals(target.envelope):
        return None
    try:
        inset = float(settings['elefant_foot_compensation'])
        width = float(settings['initial_layer_line_width'])
    except (KeyError,TypeError,ValueError):
        return None
    walls = [w for _,_,w,role in layer.segments if role=='Outer wall']
    if (not 0<=inset<=1 or not 0<width<=3 or not walls
            or any(abs(w-width)>.001 for w in walls)):
        return None
    centres = target.buffer(-inset-width/2)
    if centres.is_empty:
        return None
    # Match the round line ends used by paths(). Infer no contact beyond them.
    reference = centres.buffer(width/2,quad_segs=4)
    model = paths(layer,MODEL)
    residual = differences(reference,model,allowance)
    gaps = [p for p in geo.get_parts(reference.difference(model.buffer(allowance))) if p.area]
    largest = sorted(gaps,key=lambda p:p.area,reverse=True)[:5]
    return dict(gap_count=len(gaps),largest_gaps=[dict(area_mm2=p.area,bounds=p.bounds) for p in largest],
                inset_mm=inset,outer_width_mm=width,expected_bounds=reference.bounds,
                observed_bounds=model.bounds,residual=residual)


def probes(target,model,features,layer):
    """Compare specified thin sections along measured bed lines, in mm."""
    rows = []
    for item in features.get('probes',[]):
        if item['layer']!=layer:
            continue
        a,b = item['line_mm']
        if len(a)!=2 or len(b)!=2 or not all(map(math.isfinite,(*a,*b))) or a==b:
            raise ValueError('Use distinct finite XY probe endpoints')
        line = geo.LineString([a,b])
        for segment in geo.get_parts(target.intersection(line)):
            if not segment.length:
                continue
            covered = segment.intersection(model).length
            rows.append(dict(name=item['name'],ends_mm=[segment.coords[0],segment.coords[-1]],
                             material_mm=segment.length,covered_mm=covered,
                             missing_mm=max(0,segment.length-covered)))
    return rows


def review_layer(layers,index,tri,xy,allowance,features=None):
    layer = layers[index]
    z = layer.z
    previous = layers[index-1].z if index else 0
    def shape(height):
        return translate(cut(tri,height),*xy)
    target = shape((z+previous)/2)
    model = paths(layer,MODEL)
    support = paths(layer,{'support'})
    if model.is_empty:
        raise ValueError('No model commands on selected layer')
    report = dict(layer=index+1,z_mm=z,section_mm=(z+previous)/2,expected_mm2=target.area,
                  path_area_mm2=model.area,support_mm2=support.area,
                  support_in_void_mm2=support.intersection(target.convex_hull.difference(target)).area,
                  difference=differences(target,model,allowance),paths=[],moves=layer.moves)
    for segment,note in zip(layer.segments,layer.annotations,strict=True):
        a,b,w,role = segment
        report['paths'].append(dict(**note,a=a,b=b,width_mm=w,role=role,group=group(role)))
    report['probes'] = probes(target,model,features or {},index+1)
    if not index:
        upper = shape(float(tri[:,:,2].max())-layer.z/2)
        report['opposite_face_difference'] = differences(upper,model,allowance)
        report['face_distinct'] = target.symmetric_difference(upper).area>1e-6
    else:
        prev = layers[index-1]
        lower = shape((previous+(layers[index-2].z if index>1 else 0))/2)
        base = paths(prev,MODEL)
        rests = paths(prev,{'support'})
        report.update(exposed_section_mm2=target.difference(lower.buffer(allowance)).area,
                      unsupported=list(spans(layer,base,allowance)),
                      with_support=list(spans(layer,base.union(rests),allowance)))
    return report,target


COLORS = dict(model='#178074',support='#9668b8',bridge='#d47611',roof='#438cca',auxiliary='#9da6ac')


def render(report,target,bounds,filters,footprints):
    img = Image.new('RGB',(1100,820),'#f5f7f6')
    draw = ImageDraw.Draw(img)
    x,y,u,v = bounds
    scale = min(980/(u-x),590/(v-y))
    def pixel(p):
        return (550+(p[0]-(u+x)/2)*scale,435-(p[1]-(v+y)/2)*scale)
    ink = '#16313d'
    draw.text((40,24),f"Plate {report['plate']}   /   Layer {report['layer']}   /   Z {report['z_mm']:g} mm",
              font=font(30,True),fill=ink)
    draw.text((40,73),'Commanded paths   •   '+('estimated widths' if footprints else 'centrelines')+
              '   /   dark outline = intended section   /   red = start',font=font(19),fill=ink)
    for p in geo.get_parts(target):
        for ring in [p.exterior,*p.interiors]:
            draw.line([pixel(q) for q in ring.coords],fill=ink,width=2)
    for p in report['paths']:
        if p['group'] in filters:
            a,b = pixel(p['a']),pixel(p['b'])
            draw.line([a,b],fill=COLORS[p['group']],width=max(1,round(scale*p['width_mm'])) if footprints else 2)
            if p['start']:
                draw.ellipse((a[0]-3,a[1]-3,a[0]+3,a[1]+3),fill='#d44238')
    for probe in report.get('probes',[]):
        draw.line([pixel(p) for p in probe['ends_mm']],fill='#151545',width=4)
    for span in report.get('with_support',[]):
        draw.line([pixel(p) for p in span['ends_mm']],fill='#da4784',width=3)
    if report.get('with_support'):
        draw.text((40,102),'Pink = outside preceding paths including support',font=font(16),fill='#aa245c')
    for i,k in enumerate(filters):
        draw.text((40+200*i,760),k.title(),font=font(21,True),fill=COLORS[k])
    return img


def studio_diagnostics(log,terminal,matched):
    """Retain line numbers without exposing log contents or masking unrelated errors."""
    known,other = [],[]
    for i,line in enumerate(log.splitlines(),1):
        if not re.search(r'\[(error|warning|fatal)\]|Invalid T command',line,re.I):
            continue
        if (matched and terminal.get('matches_project_window') and terminal.get('after_model')
                and re.search(r'\[error\]\s+\[GCodeProcessor.cpp:\d+ process_T\] Invalid T command \(T65535\)\.$',line)):
            known.append(i)
        else:
            other.append(i)
    return dict(end_program_lines=known,other_lines=other)


def run(job,plate,layers,xy,allowance,filters=None,footprints=False):
    stl = source_path(job,'model.stl')
    root = stl.parent
    if not math.isfinite(allowance) or allowance<0 or len(xy)!=2 or not all(map(math.isfinite,xy)):
        raise ValueError('Declare XY translation and nonnegative comparison allowance in mm')
    files = ['model.stl',job+'.3mf',job+'.gcode.3mf']
    for name in ('inspection.json','installed.json','features.json','requirements.json','slice.log','ams2.json'):
        if (root/name).exists():
            files.append(name)
    if any((root/k).is_symlink() for k in files):
        raise ValueError('Use local regular files')
    hashes = {k:workflow.digest(root/k) for k in files}
    profile = context(ROOT)
    editable = read(root/files[1])
    settings,gcode = read(root/files[2],plate)
    parsed,terminal = parse(gcode,(0,0),review=True)
    selected = sorted({1,*layers})
    if selected[0]<1 or selected[-1]>len(parsed):
        raise ValueError('Layer outside slice')
    def optional(name):
        return json.loads((root/name).read_text()) if name in files else {}
    installed = optional('installed.json') or profiles.discover(profile)
    match = profiles.compare(profile,installed,project=profiles.effective(editable),
                             sliced=profiles.effective(settings))
    match['catalog_version'] = installed.get('catalog_version')
    pending,advisories = [],[]
    if terminal['command_lines']:
        lines = gcode.splitlines()
        n = terminal['command_lines'][0]
        stock = settings.get('machine_end_gcode') or ''
        terminal['matches_project_window'] = (len(terminal['command_lines'])==1 and
            3<=n<=len(lines)-2 and '\n'.join(lines[n-3:n+2]) in stock)
        if not (terminal['after_model'] and terminal['matches_project_window']):
            pending.append('Unexpected T65535 location or sequence')
    if 'slice.log' in files:
        machine = profiles.machine_evidence(settings)
        matched = len(machine)==3 and machine==installed.get('machine_evidence') and match['matched']
        diagnostics = studio_diagnostics((root/'slice.log').read_text(errors='replace'),terminal,matched)
        terminal['diagnostics'] = diagnostics
        if diagnostics['other_lines']:
            pending.append('Unresolved Studio diagnostics in slice.log')
        if diagnostics['end_program_lines']:
            advisories.append('Studio flagged T65535 in the matched machine end program. Verify compatibility before dispatch.')
    if not match['matched']:
        pending.append('Profile conflict or missing installed evidence')
    if editable!=settings:
        pending.append('Effective project and slice settings differ')
    if len({a['object'] for layer in parsed for a in layer.annotations if a['object']})>1:
        pending.append('Multiple objects. Verify registration separately.')
    if 'inspection.json' in files:
        studio.check_receipt(optional('inspection.json'),hashes[files[2]],profile,plate)
    else:
        pending.append('MCP inspection missing')
    data = stl.read_bytes()
    for key in files[1:3]:
        try:
            with zipfile.ZipFile(root/key) as archive:
                model = {n:archive.read(n) for n in archive.namelist()
                         if n.endswith('.model') or n=='Metadata/model_settings.config'}
            actual = studio.geometry(model,data)
            if math.dist(actual[:2],xy)>.001:
                pending.append(key+' translation differs from declared XY')
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,studio.ET.ParseError):
            pending.append(key+' geometry or multi-plate transform requires manual review')
    topology = mesh.checked(data)
    if topology['errors'] or abs(topology['min_mm'][2])>1e-5:
        raise ValueError('Use a checked upright STL seated at Z=0')
    tri = triangles(data)
    if abs(topology['max_mm'][2]-parsed[-1].z)>parsed[0].z:
        pending.append('Layer stack height differs from mesh')
    bounds = geo.MultiPoint([point for i in selected for a,b,w,r in parsed[i-1].segments
                             for point in (a,b)]+[(x+xy[0],y+xy[1]) for x,y in
                             (topology['min_mm'][:2],topology['max_mm'][:2])]).bounds
    out = Path(tempfile.mkdtemp(prefix='layers-',dir=root))
    version = re.search(r'^; BambuStudio (\S+)',gcode,re.M)
    if not version:
        pending.append('Studio version unavailable')
    estimates = {}
    for key,pattern in [('time',r'total estimated time: ([^\n]+)'),
                        ('mass_g',r'total filament weight \[g\] : ([\d.]+)')]:
        found = re.search(pattern,gcode)
        estimates[key] = found[1].strip() if found else None
    report = dict(estimates=estimates,terminal=terminal,method='layers-v1',job=job,plate=plate,member=f'Metadata/plate_{plate}.gcode',
                  studio=version[1] if version else None,files=hashes,profile=match,
                  settings={k:settings.get(k) for k in (*studio.VARIABLES,'seam_position','wall_loops',
                            'enable_support','support_type','top_shell_layers','sparse_infill_density')},
                  allowance_mm=allowance,translation_mm=xy,layer_count=len(parsed),layers=[],
                  pending=pending,advisories=advisories,artifacts={},print_ready=False,
                  limits='Upright single STL. Review sparse infill, custom moves, seams, support access, '
                         'registration and compensation manually. Width buffers estimate commanded coverage.')
    if 'ams2.json' in files:
        report['conditioning'] = drying.plan(**optional('ams2.json'))
        advisories.append('Verify AMS slot mapping, conditioning and actual filament against the plate.')
    features = optional('features.json')
    for item in features.get('probes',[]):
        if item['layer'] not in selected:
            pending.append('Missing probe layer for '+item['name'])
    for i in selected:
        row,target = review_layer(parsed,i-1,tri,xy,allowance,features)
        for probe in features.get('probes',[]):
            if probe['layer']==i and not any(p['name']==probe['name'] for p in row['probes']):
                pending.append('Probe misses intended material: '+probe['name'])
        for probe in row['probes']:
            if probe['missing_mm']>allowance+1e-6:
                pending.append('Uncovered section at '+probe['name'])
        row.update(plate=plate)
        if i==1:
            diagnostic = rectangular_base(target,parsed[0],settings,allowance)
            if diagnostic:
                row['rectangular_base'] = diagnostic
        if i==1 and not row['face_distinct']:
            row['orientation_note'] = 'Top and bottom sections indistinguishable. Check a second datum.'
        if i==1 and max(row['difference'][k] for k in ('missing_mm2','excess_mm2'))>1e-5:
            residual = row.get('rectangular_base',{}).get('residual')
            if residual and max(residual['missing_mm2'],residual['excess_mm2'])<=1e-5:
                row['footprint_note'] = 'Difference explained by rectangular compensation within allowance.'
            else:
                pending.append('First layer differs from intended face')
        name = f'layer-{i}.png'
        render(row,target,bounds,filters or list(COLORS),footprints).save(out/name)
        report['artifacts'][name] = workflow.digest(out/name)
        report['layers'].append(row)
    report['quality'] = quality.layer_review(report,features,optional('requirements.json'))
    if features.get('claims'):
        from datetime import date
        claims = quality.guidance(features['claims'],profiles.effective(settings),date.today().isoformat())
        report['quality']['guidance'] = claims
        if claims['conflicts'] or claims['excluded']:
            pending.append('Reconcile conditional guidance before applying process advice')
    if any(workflow.digest(root/k)!=h for k,h in hashes.items()):
        raise ValueError('Inputs changed during analysis')
    (out/'layers.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    (out/'report.md').write_text('# Commanded paths\n\n'+report['limits']+'\n\n'+'\n'.join(
        ['- '+p for p in pending+advisories]+[f'\n![{k}]({k})' for k in report['artifacts']]))
    return out


def compare(reports):
    """Compare process variants with matching mesh, sampling and region definitions."""
    rows = []
    baseline = None
    for path in reports:
        data = json.loads(path.read_text())
        root = path.parent.parent
        if (data['job']!=root.name or data['method']!='layers-v1'
                or not {'model.stl',root.name+'.3mf',root.name+'.gcode.3mf'}<=data['files'].keys()
                or not data['layers'] or data['layers'][0]['layer']!=1
                or any(f"layer-{r['layer']}.png" not in data['artifacts'] for r in data['layers'])):
            raise ValueError('Wrong revision')
        for folder,files in ((root,data['files']),(path.parent,data['artifacts'])):
            for name,digest in files.items():
                if Path(name).name!=name or (folder/name).is_symlink() or workflow.digest(folder/name)!=digest:
                    raise ValueError('Missing or changed input')
        signature = (data['files']['model.stl'],data['files'].get('features.json'),
                     data['translation_mm'],data['allowance_mm'],
                     [(r['layer'],r['section_mm']) for r in data['layers']],
                     [data['profile']['fields'][k]['values']['saved'] for k in profiles.FIELDS if k!='process_preset'])
        if baseline is not None and signature!=baseline:
            raise ValueError('Use matching geometry, materials, regions and comparison planes')
        baseline = signature
        metrics = dict(unsupported_mm=sum(s['length_mm'] for r in data['layers'] for s in r.get('with_support',[])),
                       support_mm2=sum(r['support_mm2'] for r in data['layers']),
                       starts=sum(p['start'] for r in data['layers'] for p in r['paths'] if p['role']=='Outer wall'))
        evidence = workflow.digest(path)
        rows.append(dict(name=data['job'],checks=dict(inputs=dict(value='pending' if data['pending'] else 'pass',
                                                                 evidence=evidence)),
                         metrics={k:dict(value=v,evidence=evidence) for k,v in metrics.items()}))
    result = quality.compare(['inputs'],['unsupported_mm','support_mm2','starts'],rows)
    result.update(candidates=rows,limitation='Selected layer proxies only. Check finish, support removal, cost and physical samples.')
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('plate',type=int)
    parser.add_argument('layers',type=int,nargs='+')
    parser.add_argument('--xy',type=float,nargs=2,required=True)
    parser.add_argument('--allowance',type=float,required=True)
    parser.add_argument('--filters',choices=list(COLORS),nargs='+')
    parser.add_argument('--footprints',action='store_true')
    try:
        print(run(**vars(parser.parse_args())))
    except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,geo.errors.GEOSException) as exc:
        parser.error(str(exc))
