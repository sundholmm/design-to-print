"""Offline editable project variants and checked Studio output."""
from hashlib import sha256
import io
import json
import os
import sys
from bisect import bisect_left
import re
import subprocess
import uuid
from xml.etree import ElementTree as ET
import zipfile

from .mesh import FACET
from .local import missing
from .integrations import STUDIO

SETTINGS = 'Metadata/project_settings.config'
PLATE = 'Metadata/plate_1.gcode'
WIDTHS = ('line_width', 'outer_wall_line_width', 'inner_wall_line_width', 'initial_layer_line_width',
          'initial_layer_infill_line_width', 'top_surface_line_width',
          'sparse_infill_line_width', 'internal_solid_infill_line_width')
VARIABLES = (*WIDTHS, 'layer_height', 'wall_generator', 'min_bead_width')


def archive(path, sliced):
    raw = path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(set(z.namelist())) != len(z.infolist()) or sum(m.file_size for m in z.infolist()) > 256*1024**2:
            raise ValueError('Duplicate members or project exceeds 256 MiB uncompressed')
        if [n for n in z.namelist() if n.lower().endswith('.gcode')] != ([PLATE] if sliced else []):
            raise ValueError('Expected one Studio plate or an unsliced template')
        files = {name:z.read(name) for name in z.namelist()}
    return files, json.loads(files[SETTINGS]), sha256(raw).hexdigest()


def validate(settings, profile):
    if missing(profile):
        raise ValueError('Complete the local machine and material profile first')
    if settings['printer_model'].removeprefix('Bambu Lab ').replace(' ','').lower() != profile['printer'].replace(' ','').lower():
        raise ValueError('Printer model and machine preset disagree')
    expected = dict(printer_settings_id=profile['machine_preset'], print_settings_id=profile['process_preset'],
                    filament_settings_id=[profile['filament_preset']], curr_bed_type=profile['plate'],
                    nozzle_diameter=[str(profile['nozzle_mm'])])
    for key, value in expected.items():
        if settings.get(key) != value:
            raise ValueError('Profile mismatch: ' + key)
    if settings.get('wall_generator') not in ('arachne','classic'):
        raise ValueError('Unknown generator')
    if any(settings[k] != settings['line_width'] for k in WIDTHS):
        raise ValueError('Expected uniform process widths')


def variants(widths, heights, minimums, generators):
    for height in heights:
        for width in widths:
            for generator in generators:
                for minimum in ([None] if generator == 'classic' else minimums):
                    if not (0 < height <= 2 and 0 < width <= 3 and
                            (minimum is None or 1 <= minimum <= 100)):
                        raise ValueError('Out-of-range experiment parameter')
                    values = dict.fromkeys(WIDTHS, f'{width:g}')
                    values.update(wall_generator=generator, layer_height=f'{height:g}')
                    if minimum is not None:
                        values['min_bead_width'] = f'{minimum}%'
                    yield values


def geometry(files, data):
    """Compare translated triangle multisets in mm and derive the actual XY transform."""
    def xml(name):
        return ET.fromstring(files[name])
    def translation(node):
        values = list(map(float, node.get('transform').split()))
        if len(values) != 12 or values[:9] != [1,0,0,0,1,0,0,0,1]:
            raise ValueError('Rotation or scaling requires a matching reoriented STL')
        return values[9:]
    plate, = xml('Metadata/model_settings.config').findall('.//plate')
    if len(plate.findall('model_instance')) != 1:
        raise ValueError('Expected exactly one instance on the plate')
    doc = xml('3D/3dmodel.model')
    item, = doc.findall('.//{*}item')
    component, = doc.findall('.//{*}component')
    path, = [v for k,v in component.attrib.items() if k.endswith('}path')]
    obj = xml(path.lstrip('/'))
    if any(d.get('unit','millimeter') != 'millimeter' for d in (doc,obj)):
        raise ValueError('Expected millimetre geometry')
    shift = [a+b for a,b in zip(translation(item),translation(component))]
    verts = [tuple(float(n.get(k)) for k in 'xyz') for n in obj.findall('.//{*}vertex')]
    faces = [tuple(verts[int(n.get(k))] for k in ('v1','v2','v3')) for n in obj.findall('.//{*}triangle')]
    if len(data) < 84 or int.from_bytes(data[80:84],'little') != len(faces):
        raise ValueError('Mesh triangle count mismatch')
    source = [(r[3:6],r[6:9],r[9:12]) for r in FACET.iter_unpack(memoryview(data)[84:])]
    # Recentring in Studio collapses sub-picometre CAD noise around zero.
    # Normalize both sides before matching. Keep triangle multiplicity and winding.
    source = [tuple(tuple(0. if abs(x)<1e-10 else x for x in v) for v in tri)
              for tri in source]
    axes = [sorted(set(axis)) for axis in zip(*(v for tri in source for v in tri))]
    low = tuple(axis[0] for axis in axes)
    origin = tuple(map(min, zip(*verts)))
    def match(value, axis):
        i = bisect_left(axis,value)
        nearest = min(axis[max(0,i-1):i+1], key=lambda x: abs(x-value))
        if not abs(nearest-value) <= .00005:
            raise ValueError('Vertex coordinates differ from STL')
        return nearest
    def vertex(v):
        return tuple(match(v[i]-origin[i]+low[i],axis) for i,axis in enumerate(axes))
    def canonical(t):
        return min(t, t[1:]+t[:1], t[2:]+t[:2])
    raw = sorted(map(canonical,source))
    assembled = sorted(canonical(tuple(map(vertex,t))) for t in faces)
    if raw != assembled or abs(origin[2]+shift[2]) > .001:
        raise ValueError('Project mesh differs from STL or is not on bed')
    return tuple(round(x+y-z,5) for x,y,z in zip(shift,origin,low))


EXPORT_MESSAGES = {
    'restricted': 'Studio export needs macOS graphics access. No Studio process started. '
                  'Use an approved graphics session or analyze an existing slice.',
    'missing': 'Studio executable missing at the configured path. Check installation or DTP_STUDIO.',
    'denied': 'Studio executable access denied. Check permissions.',
    'failed': 'Studio export failed. Inspect slice.log. Do not retry a crash.',
    'timeout': 'Studio export timed out. Inspect slice.log before proceeding.',
}


def export_status():
    # Even CLI export can initialize AppKit for thumbnails. Never launch to probe.
    installed = STUDIO.is_file()
    restricted = sys.platform=='darwin' and os.environ.get('CODEX_SANDBOX')=='seatbelt'
    state = ('restricted' if restricted else 'missing' if not installed else
             'denied' if not os.access(STUDIO,os.X_OK) else 'unverified')
    return dict(installed=installed, restricted=restricted, state=state,
                guidance=EXPORT_MESSAGES.get(state,'No known launch blocker. Graphics and slicing untested.'))


def require_graphics():
    status = export_status()
    if status['restricted']:
        raise ValueError(status['guidance'])


def require_export():
    status = export_status()
    if status['state'] != 'unverified':
        raise ValueError(status['guidance'])


def write_project(job, template, settings):
    project = job/(job.name+'.3mf')
    with zipfile.ZipFile(project,'x',zipfile.ZIP_DEFLATED) as z:
        for name, value in template.items():
            z.writestr(name,json.dumps(settings, indent=2) if name==SETTINGS else value)
    return project


def slice_project(job, template, settings):
    require_export()
    project = write_project(job,template,settings)
    output = job/(job.name+'.gcode.3mf')
    if output.exists() or output.is_symlink():
        raise ValueError('Use a fresh export job')
    with (job/'slice.log').open('xb') as log:
        try:
            subprocess.run([STUDIO,'--orient','0','--arrange','0','--slice','1','--export-3mf',
                            output.name,'--outputdir',str(job),project.name],
                           cwd=job,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
        except subprocess.TimeoutExpired as exc:
            raise ValueError(EXPORT_MESSAGES['timeout']) from exc
        except (OSError,subprocess.CalledProcessError) as exc:
            raise ValueError(EXPORT_MESSAGES['failed']) from exc
    if not output.is_file() or not output.stat().st_size:
        raise ValueError(EXPORT_MESSAGES['failed'])


def combine(templates, names, positions):
    """Place translated single-part Studio projects side by side in one editable project."""
    if len(templates)<2 or len({t[SETTINGS] for t in templates})!=1:
        raise ValueError('Combine two or more projects with identical settings')
    def one(pattern, text):
        found = re.findall(pattern,text,re.S)
        if len(found)!=1:
            raise ValueError('Expected a plain single-part Studio project')
        return found[0]
    config = 'Metadata/model_settings.config'
    parts = dict(resources=[],build=[],rels=[],objects=[],instances=[],cuts=[])
    meshes = {}
    for k,(files,name,(x,y)) in enumerate(zip(templates,names,positions)):
        fresh = lambda text: re.sub('UUID="[^"]*"',lambda m: f'UUID="{uuid.uuid5(uuid.NAMESPACE_OID,f"{k} {m.start()} {text[:9]}")}"',text)
        model,settings = files['3D/3dmodel.model'].decode(),files[config].decode()
        path = one('p:path="(/[^"]+)"',model)
        mesh = files[path.lstrip('/')].decode()
        if any(x in mesh for x in ('paint_','mmu_segmentation')):
            raise ValueError('Painted or annotated faces require manual revision')
        target = f'/3D/Objects/object_{k+1}.model'
        mesh = fresh(mesh.replace(one('<object id="[0-9]+"',mesh),f'<object id="{2*k+1}"'))
        meshes[target.lstrip('/')] = mesh.encode()
        block = one('  <object id="[0-9]+" [^>]*type="model">.*?  </object>\n',model)
        block = re.sub('<object id="[0-9]+"',f'<object id="{2*k+2}"',block)
        block = re.sub('objectid="[0-9]+"',f'objectid="{2*k+1}"',block).replace(path,target)
        parts['resources'].append(fresh(block))
        item = one('  <item [^>]*/>\n',model)
        if not re.search('transform="1 0 0 0 1 0 0 0 1 [^" ]+ [^" ]+ 0"',item):
            raise ValueError('Rotation or scaling requires a matching reoriented STL')
        item = re.sub('transform="[^"]*"',f'transform="1 0 0 0 1 0 0 0 1 {x:g} {y:g} 0"',item)
        parts['build'].append(fresh(re.sub('objectid="[0-9]+"',f'objectid="{2*k+2}"',item)))
        parts['rels'].append(f' <Relationship Target="{target}" Id="rel-{k+1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
        entry = one('  <object id="[0-9]+">.*?  </object>\n',settings)
        old = one('<metadata key="source_file" value="([^"]*)"/>',entry)
        entry = re.sub('<object id="[0-9]+">',f'<object id="{2*k+2}">',entry).replace(f'value="{old}"',f'value="{name}"')
        parts['objects'].append(re.sub(' uuid="[^"]*"',f' uuid="{uuid.uuid5(uuid.NAMESPACE_OID,name)}"',entry))
        instance = one('    <model_instance>.*?    </model_instance>\n',settings)
        instance = re.sub('(key="object_id" value=")[0-9]+',rf'\g<1>{2*k+2}',instance)
        parts['instances'].append(re.sub('(key="identify_id" value=")[0-9]+',rf'\g<1>{15+k}',instance))
        parts['cuts'].append(f' <object id="{k+1}">\n  <cut_id id="0" check_sum="1" connectors_cnt="0"/>\n </object>\n')
    first = templates[0]
    model,settings = first['3D/3dmodel.model'].decode(),first[config].decode()
    def swap(pattern, rows, text):
        return text.replace(one(pattern,text),''.join(rows))
    model = swap('  <object id="[0-9]+" [^>]*type="model">.*?  </object>\n',parts['resources'],model)
    model = swap('  <item [^>]*/>\n',parts['build'],model)
    settings = swap('  <object id="[0-9]+">.*?  </object>\n',parts['objects'],settings)
    settings = swap('    <model_instance>.*?    </model_instance>\n',parts['instances'],settings)
    # Studio regenerates plate pictures. Stale single-part thumbnails would mislead.
    settings = re.sub('    <metadata key="(thumbnail|thumbnail_no_light|top|pick)_file" value="[^"]*"/>\n','',settings)
    rels = first['3D/_rels/3dmodel.model.rels'].decode()
    rels = swap(' <Relationship [^>]*/>\n',parts['rels'],rels)
    cuts = first['Metadata/cut_information.xml'].decode()
    cuts = swap(' <object id="[0-9]+">.*? </object>\n',parts['cuts'],cuts)
    result = {k:v for k,v in first.items() if not k.endswith('.png') and not k.startswith('3D/Objects/')}
    result |= meshes | {'3D/3dmodel.model':model.encode(),config:settings.encode(),
                        '3D/_rels/3dmodel.model.rels':rels.encode(),'Metadata/cut_information.xml':cuts.encode()}
    for name in ('3D/3dmodel.model',config,'3D/_rels/3dmodel.model.rels','Metadata/cut_information.xml'):
        ET.fromstring(result[name])
    return result


def check_receipt(receipt, digest, profile, plate=1):
    selection = receipt['selection']
    result = receipt['inspection']
    if (selection['plate_index'] != plate-1 or result['plateInternalPath'] != f'Metadata/plate_{plate}.gcode'
            or selection['bambu_model'] != profile['printer'].lower()
            or selection['nozzle_diameters'] != [profile['nozzle_mm']]
            or result['model'] != selection['bambu_model']
            or result['nozzleDiameters'] != selection['nozzle_diameters']
            or not selection['bed_type'] or result['bedType'] != selection['bed_type']
            or (profile['plate'] == 'Textured PEI Plate' and result['bedType'] != 'textured_plate')
            or receipt['artifact']['sha256'] != digest or result['sha256'] != digest):
        raise ValueError('Mismatched MCP inspection')
    if 'preview' in receipt:
        preview = receipt['preview']
        if preview['artifact_sha256'] != digest or preview['plate_index'] != plate-1:
            raise ValueError('Mismatched MCP preview')


def evidence(job, profile):
    data = (job/'model.stl').read_bytes()
    editable, settings, project_hash = archive(job/(job.name+'.3mf'), False)
    sliced, actual, digest = archive(job/(job.name+'.gcode.3mf'), True)
    validate(settings,profile)
    if actual != settings:
        raise ValueError('Editable and sliced settings differ')
    origin = geometry(editable,data)
    if geometry(sliced,data) != origin:
        raise ValueError('Plate transform changed')
    gcode = sliced[PLATE].decode()
    if (job/'plate_1.gcode').read_bytes()!=sliced[PLATE]:
        raise ValueError('Result and embedded toolpaths differ')
    lines = set(gcode.splitlines())
    for key in (*VARIABLES, 'initial_layer_print_height'):
        if f'; {key} = {settings[key]}' not in lines:
            raise ValueError('G-code setting mismatch: '+key)
    review = json.loads((job/'review.json').read_text())
    if review.get('plate') not in ('1',1) or review.get('sliced_file') != job.name+'.gcode.3mf':
        raise ValueError('Review must name plate 1 and the exact sliced file')
    if review.get('sha256') and review['sha256'] != digest:
        raise ValueError('Stale review digest')
    inspected = (job/'inspection.json').exists()
    if inspected:
        check_receipt(json.loads((job/'inspection.json').read_text()), digest, profile)
    result = json.loads((job/'result.json').read_text())
    plate, = result['sliced_plates']
    if result['return_code']!=0 or int(plate['id'])!=1:
        raise ValueError('Studio did not finish plate 1')
    filament, = plate['filaments']
    log = (job/'slice.log').read_text(errors='replace')
    notes = []
    if plate['warning_message']:
        notes.append('Studio plate warning — see result.json')
    if 'Invalid T command (T65535)' in log:
        notes.append('Studio processor rejected T65535 in slice.log.')
    if any(re.search(r'\[(error|warning|fatal)\]', line, re.I) and 'Invalid T command (T65535)' not in line
           for line in log.splitlines()):
        notes.append('Studio diagnostic — see slice.log')
    time = re.search(r'total estimated time: ([^\n]+)',gcode)[1]
    seconds = sum(int(v)*{'d':86400,'h':3600,'m':60,'s':1}[u] for v,u in re.findall(r'(\d+)([dhms])', time))
    if not seconds or abs(seconds-plate['total_predication'])>2:
        raise ValueError('Conflicting time estimates')
    row = dict(job=job.name, generator=settings['wall_generator'], width=float(settings['line_width']),
               height=float(settings['layer_height']), minimum=settings['min_bead_width'] if settings['wall_generator']=='arachne' else None,
               seconds=seconds, grams=filament['total_used_g'],
               length_mm=float(re.search(r'^; total filament length \[mm\] : ([\d.]+)',gcode,re.M)[1]),
               studio=re.search(r'^; BambuStudio (\S+)',gcode,re.M)[1],
               sha256=digest, mesh_sha256=sha256(data).hexdigest(), project_sha256=project_hash,
               end_code_sha256=sha256(settings['machine_end_gcode'].encode()).hexdigest(),
               inspected=inspected, warnings=notes)
    return row, data, settings, origin, gcode


def remesh(template, source, replacement):
    """Replace only the unpainted mesh of a translated single-part Studio project."""
    origin = geometry(template,source)
    doc = ET.fromstring(template['3D/3dmodel.model'])
    component, = doc.findall('.//{*}component')
    path, = [v.lstrip('/') for k,v in component.attrib.items() if k.endswith('}path')]
    obj = ET.fromstring(template[path])
    mesh, = obj.findall('.//{*}mesh')
    if any(set(t.attrib)!={'v1','v2','v3'} for t in mesh.findall('.//{*}triangle')):
        raise ValueError('Painted or annotated faces require manual revision')
    vertices = mesh.findall('.//{*}vertex')
    # Both inputs have the same envelope and a minimum corner at the origin.
    low = [min(float(p.get(axis)) for p in vertices) for axis in 'xyz']
    indices,faces = {},[]
    for row in FACET.iter_unpack(memoryview(replacement)[84:]):
        a,b,c = [indices.setdefault(row[i:i+3],len(indices)) for i in (3,6,9)]
        faces.append(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>')
    points = [f'<vertex x="{x+low[0]}" y="{y+low[1]}" z="{z+low[2]}"/>' for x,y,z in indices]
    # Preserve namespace declarations, extension prefixes and transforms byte-for-byte.
    xml = template[path]
    for tag,rows in [('vertices',points),('triangles',faces)]:
        pattern = f'<{tag}>.*?</{tag}>'.encode()
        xml,count = re.subn(pattern,(f'<{tag}>'+''.join(rows)+f'</{tag}>').encode(),xml,flags=re.S)
        if count!=1:
            raise ValueError('Expected one plain Studio mesh')
    result = template | {path:xml}
    if geometry(result,replacement)!=origin:
        raise ValueError('Replacement moved on the plate')
    return result
