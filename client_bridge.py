"""Client entry point. The offline MCP never starts a printer server."""
import json
import math
import re
import subprocess
import base64
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dtp.paths import ROOT, find_jobs
from dtp.integrations import preview_python
from dtp.organizer import Brief, DividerBrief

from dtp import studio, intent, demo, local, onboard, quality, drying, choices, patterns, engineering, mechanics
import workflow

def offline_tool(name,description,required,properties):
    return dict(name=name,description=description,
                inputSchema={'type':'object','required':required,'additionalProperties':False,
                             'properties':properties})


STRING = {'type':'string'}
NUMBER = {'type':'number'}
PARAMETERS = dict(name=STRING,length=NUMBER,wall=NUMBER,gap=NUMBER,build={'type':'boolean'})
TOOLS = [
    offline_tool('dtp_review','Run the same evidence gate as workflow.py for a local job. Stage preflight works before a mesh exists, '
                 'design before slicing, check after slice review. Returns errors and displayed unknowns. Never grants print permission.',
                 ['job','stage'],dict(job=STRING,stage={'type':'string','enum':list(workflow.MESSAGES)})),
    offline_tool('dtp_mechanics','Force and print orientation review per docs/mechanics.md. preflight and poses take a record object. '
                 'snap takes opening and span in mm. report saves the table and load diagram in a job. '
                 'fail records observed facts and unverified hypotheses and holds that revision. failures lists history. '
                 'Alignment is a review cue, not strength. No CAD, slicing or printing.',
                 ['action'],dict(action={'type':'string','enum':['preflight','poses','snap','report','fail','failures']},
                                 record={'type':'object'},job=STRING,feature=STRING,lineage=STRING,
                                 facts={'type':'array','items':STRING},hypotheses={'type':'array','items':STRING},
                                 sides={'type':'integer','enum':[1,2]},
                                 **{k:NUMBER for k in ('opening','span','seated','clearance')})),
    offline_tool('dtp_patterns','Study synthetic parts in mm. Build saves fresh headless CAD copies. No real fit claims.',
                 ['name','family'],dict(PARAMETERS,family={'type':'string','enum':list(patterns.FAMILIES)},radius=NUMBER)),
    offline_tool('dtp_forms','Compare enclosure radii with a centred rectangular payload including allowances. '
                 'Build creates a separate synthetic CAD case and cap.',
                 ['name','payload'],dict(PARAMETERS,payload={'type':'array','items':NUMBER,'minItems':3,'maxItems':3},
                    radii={'type':'array','items':NUMBER,'minItems':2,'maxItems':8},
                    objective={'type':'string','enum':['touch','material','capacity']})),
    offline_tool('dtp_engineering','Calculate clearance stacks, beam estimates, alternative costs or archive estimates. '
                 'Supply inputs per docs/offline.md. No strength or fit certification.',
                 ['action','inputs'],dict(action={'type':'string','enum':['fit','beam','compare','archives']},
                                          inputs={'type':'object'})),
    offline_tool('dtp_reference','Measure annotated features using a known planar rectangle. '
                 'Supply a source job with plane.json and image. Results are estimates.',
                 ['name','source'],dict(name=STRING,source=STRING)),
    offline_tool('dtp_path_view','Create a local HTML viewer from a saved layer report.',
                 ['job','folder'],dict(job=STRING,folder=STRING)),
    offline_tool('dtp_benchmark','Run the deterministic offline planning benchmark without building or slicing.',[],dict(phrasing={'type':'boolean'})),
    offline_tool('dtp_orca_replay','Experimental read-only replay of one labelled saved OrcaSlicer plate. Always pending.',
                 ['name'],dict(name=STRING)),
    offline_tool('dtp_replay_plate','Recheck a mixed plate and its paths from saved evidence without launching Studio.',
                 ['name'],dict(name=STRING)),
    dict(name='dtp_mixed_plate', description='Slice 2–16 trusted plain single-object Studio jobs together in a fresh local job. '
         'Supply objects keyed by job name with supported object overrides per docs/offline.md. No dispatch.',
         inputSchema={'type':'object','required':['name','objects'],'additionalProperties':False,
                      'properties':{'name':{'type':'string'},'prepare_only':{'type':'boolean','description':'Write only the editable project without launching Studio.'},'objects':{'type':'object',
                                    'minProperties':2,'maxProperties':16,'additionalProperties':{'type':'object'}}}}),
    dict(name='dtp_choices', description='Get next-step choices for the host question UI. Adapt to the current job. No actions or approval.',
         inputSchema={'type':'object','required':['stage'],'additionalProperties':False,
                      'properties':{'stage':{'type':'string','enum':list(choices.PROMPTS)}}}),
    dict(name='dtp_drying', description='Offline AMS 2 Pro chamber review. Supply target 1–4 and four slots in order. '
         'Use null for empty, otherwise family, grade, spool_max_c, storage and sourced AMS recipe {c,hours,source}. '
         'No printer actions. See docs/offline.md.',
         inputSchema={'type':'object','required':['slots','target'],'additionalProperties':False,
                      'properties':{'slots':{'type':'array','minItems':4,'maxItems':4,'items':{'type':['object','null']}},
                                    'target':{'type':'integer','minimum':1,'maximum':4},
                                    **{k:{'type':'boolean'} for k in ('idle','drying','power_ready','vents_clear')},
                                    **{k:{'type':'number'} for k in ('rh_percent','air_c')}}}),
    dict(name='dtp_design', description='Plan a standalone three-pocket tray or desk cup in a fresh private job. '
         'Extract required and prohibited features, interfaces and design freedoms into intent. Supply dimensions in mm. Inspect the plan for omitted requirements before using build in a new revision. '
         'Show the matching picture and its full label table before asking. Map reply letters through measurement_guide.missing to named facts in mm. '
         'Build uses headless SolidCraft only. Resume adds answers to an earlier study.',
         inputSchema={'type':'object','required':['name'],'additionalProperties':False,
                      'properties':{'name':{'type':'string'},'idea':{'type':'string'},'resume':{'type':'string'},
                                    'intent':{'type':'object','additionalProperties':False,
                                              'properties':{k:{'type':'array','items':STRING} for k in intent.FIELDS}},
                                    'facts':{'type':'object','additionalProperties':{'type':'number'}},
                                    'build':{'type':'boolean'}}}),
    dict(name='dtp_layers', description='Review selected layers of a local Studio project and slice. '
         'Supply one-based plate and layers, verified XY translation and allowance in mm.',
         inputSchema={'type':'object','required':['job','plate','layers','xy','allowance'],'additionalProperties':False,
                      'properties':{'job':{'type':'string'},'plate':{'type':'integer','minimum':1},
                                    'layers':{'type':'array','items':{'type':'integer','minimum':1}},
                                    'xy':{'type':'array','items':{'type':'number'},'minItems':2,'maxItems':2},
                                    'allowance':{'type':'number','minimum':0}}}),
    dict(name='dtp_improve', description='Compare isolated geometric corrections. For mode orientation, '
         'supply a source job with a closed binary STL in mm. Mode bracket builds the bundled fictional '
         'SolidCraft fixture only. Never executes supplied CAD scripts or sends a print.',
         inputSchema={'type':'object','required':['name','mode'],'additionalProperties':False,
                      'properties':{'name':{'type':'string'},'mode':{'type':'string','enum':['orientation','bracket']},
                                    'source':{'type':'string'},'file':{'type':'string'},
                                    **{k:{'type':'number'} for k in ('layer','minimum','min_gain','access_radius','max_added')}}}),
    offline_tool('dtp_find_job','Find matching job names in daily and current workspaces. Read only.',
                 ['query'],{'query':STRING}),
    dict(name='dtp_screen', description='Inspect a single closed binary job STL in mm. Compare six build '
         'directions, wall samples, overhangs and potential weak points. Optional minimum and line '
         'in mm, angle from vertical in degrees, tension axis and custom up in model coordinates. '
         'Pass before and optionally before_file to compare a previous job in the same pose. '
         'Requires preview environment. Optional crosscheck requires --engineering. No CAD changes, slicing or printing.',
         inputSchema={'type':'object','required':['job'],'additionalProperties':False,
                      'properties':{'job':{'type':'string'},'file':{'type':'string'},
                                    'before':STRING,'before_file':STRING,'crosscheck':{'type':'boolean'},
                                    **{k:{'type':'number'} for k in ('minimum','line','spacing','angle')},
                                    **{k:{'type':'array','minItems':3,'maxItems':3,'items':{'type':'number'}}
                                       for k in ('tension','up')}}}),
    dict(name='dtp_repair', description='Inspect or locally slice a verified standalone tray revision with its '
         'trusted editable Studio project. Pass max_divider in mm only for an independent, unlocked divider. '
         'Rebuild and re-slice in fresh jobs. Never dispatch.',
         inputSchema={'type':'object','required':['name','source'],'additionalProperties':False,
                      'properties':{'name':{'type':'string'},'source':{'type':'string'},
                                    'retry_fill':{'type':'boolean','description':'Try concentric bottom fill on a separate copy for residual gaps.'},
                                    'max_divider':{'type':'number','minimum':.1,'maximum':500},
                                    'attempts':{'type':'integer','minimum':1,'maximum':4}}}),
    dict(name='dtp_redesign', description='Build a new standalone symmetric three-pocket organizer only. '
         'Supply fixed dimensions and minimum clear openings in mm. Uses SolidCraft CLI and preview '
         'environment, creates new private jobs and checks exported geometry. No slicing or printing.',
         inputSchema={'type':'object', 'required':['name', *Brief.__annotations__],
                      'additionalProperties':False, 'properties':{
                          'name':{'type':'string','pattern':'^[A-Za-z0-9][A-Za-z0-9_-]{0,60}$'},
                          'divider':{'type':'number','minimum':.1,'maximum':500},
                          **{k:{'type':'number','minimum':1,'maximum':500}
                             for k in (*Brief.__annotations__, 'seed')}}}),
    dict(name='dtp_quality', description='Plan print appearance, function and defect trials before CAD. '
         'Supply the brief and add relevant topics missed by English keyword hints. Advisory only.',
         inputSchema={'type':'object', 'required':['brief'], 'additionalProperties':False,
                      'properties':{'brief':{'type':'string'}, 'topics':{'type':'array',
                                    'items':{'type':'string','enum':list(quality.EXTRA)}}}}),
    dict(name='dtp_rank', description='Compare reviewer observations per docs/quality.md. '
         'Each check or metric maps to {value, evidence}. Lower penalties win in priority order.',
         inputSchema={'type':'object', 'required':['required','priorities','candidates'],
                      'additionalProperties':False, 'properties':{
                          'required':{'type':'array','items':{'type':'string'}},
                          'priorities':{'type':'array','items':{'type':'string'}},
                          'candidates':{'type':'array','items':{'type':'object',
                              'required':['name'], 'properties':{'name':{'type':'string'},
                              'checks':{'type':'object'},'metrics':{'type':'object'}}}}}}),
    dict(name='dtp_doctor', description='Check local design-to-print tools without contacting hardware.',
         inputSchema={'type': 'object', 'properties': {}, 'additionalProperties': False}),
    dict(name='dtp_demo', description='Create a fresh private example job and check supplied STL geometry. '
         'Return the report and reference image. No printing or printer connection.',
         inputSchema={'type': 'object', 'properties': {'name': {'type': 'string', 'enum': list(demo.NAMES)}},
                      'additionalProperties': False}),
    dict(name='dtp_compare', description='Show a geometric line-width and outline comparison for a local job. '
         'Requires ./install.sh --previews. Supply offset and width pairs in mm.',
         inputSchema={'type':'object', 'required':['job','file','z','variants'], 'additionalProperties':False,
                      'properties':{'job':{'type':'string'}, 'file':{'type':'string'},
                                    'z':{'type':'number'}, 'variants':{'type':'array','minItems':1,'maxItems':8,
                                    'items':{'type':'array','minItems':2,'maxItems':2,'items':{'type':'number'}}}}}),
    dict(name='dtp_experiment', description='Compare existing single-plate Studio jobs, or use one trusted '
         'editable source job to slice local Classic and Arachne variants. No upload or dispatch. '
         'Run only when the user requests this experiment. Requires the preview environment.',
         inputSchema={'type':'object','required':['name','jobs','probe_y'],'additionalProperties':False,
                      'properties':{'name':{'type':'string'},'jobs':{'type':'array','items':{'type':'string'}},
                                    'probe_y':{'type':'array','items':{'type':'number'}},
                                    'widths':{'type':'array','items':{'type':'number'},
                                              'description':'Supplying widths requests new slices. Omit for comparison only.'},
                                    'heights':{'type':'array','items':{'type':'number'}},
                                    'minimums':{'type':'array','items':{'type':'integer'}}}}),
    dict(name='dtp_guide', description='Read the shared design-to-print workflow and review rules.',
         inputSchema={'type': 'object', 'properties': {}, 'additionalProperties': False}),
]


def text(value):
    return {'type': 'text', 'text': value}


def comparison(job, file, z, variants):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', job) or not re.fullmatch(r'[\w.-]+\.stl', file):
        raise ValueError
    path = ROOT / 'jobs' / job / file
    if any(p.is_symlink() for p in (path, path.parent, path.parent.parent)) or not path.is_file():
        raise ValueError
    python = preview_python(ROOT)
    if not python.is_file():
        return [text('Run ./install.sh --previews in the project terminal first.')]
    if not isinstance(variants, list) or not 1 <= len(variants) <= 8:
        raise ValueError
    command = [python, '-m', 'dtp.preview', path, '--z', str(float(z))]
    for offset, width in variants:
        command.extend(['--variant', str(float(offset)), str(float(width))])
    try:
        proc = subprocess.run(command, cwd=ROOT, timeout=60, capture_output=True, text=True, check=True)
    except subprocess.SubprocessError:
        raise ValueError from None
    out = Path(proc.stdout.strip())
    return [text((out/'comparison.json').read_text()),
            {'type':'image', 'mimeType':'image/png',
             'data':base64.b64encode((out/'comparison.png').read_bytes()).decode()}]


def experiment(name, jobs, probe_y, widths=None, heights=None, minimums=None):
    if not isinstance(jobs,list) or not 1 <= len(jobs) <= 24:
        raise ValueError
    for value in [name,*jobs]:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', value):
            raise ValueError
    python = preview_python(ROOT)
    if not python.is_file():
        return [text('Run ./install.sh --previews in the project terminal first.')]
    def numbers(values):
        if not isinstance(values,list) or not 1 <= len(values) <= 24:
            raise ValueError
        return [str(float(value)) for value in values]
    command = [python,'-m','dtp.experiment']
    if widths is None:
        if heights is not None or minimums is not None:
            raise ValueError
        command.extend(['compare', name, '--jobs', *jobs])
    else:
        source, = jobs
        folder = ROOT/'jobs'/source
        project, mesh = folder/(source+'.3mf'), folder/'model.stl'
        if any(p.is_symlink() for p in (project,mesh,folder,folder.parent)):
            raise ValueError
        command.extend(['run',name,'--template',project,'--mesh',mesh,
                        '--widths',*numbers(widths),'--heights',*numbers(heights)])
        if minimums is not None:
            if not isinstance(minimums,list) or not all(type(v) is int for v in minimums):
                raise ValueError
            command.extend(['--minimums',*map(str,minimums)])
    command.extend(['--probe-y',*numbers(probe_y)])
    try:
        subprocess.run(command,cwd=ROOT,timeout=600,check=True,capture_output=True)
    except subprocess.CalledProcessError as exc:
        for message in studio.EXPORT_MESSAGES.values():
            if message.encode() in exc.stderr:
                return [text(message)]
        raise ValueError from None
    except subprocess.SubprocessError:
        raise ValueError from None
    out = ROOT/'jobs'/name
    return [text((out/'report.md').read_text())] + [
        {'type':'image','mimeType':'image/png',
         'data':base64.b64encode((out/(layer+'.png')).read_bytes()).decode()}
        for layer in ('first','middle','top')]


def redesign(name, seed=None, divider=None, **inputs):
    if (not isinstance(name, str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,60}', name)
            or set(inputs) != set(Brief.__annotations__)):
        raise ValueError
    if divider is not None:
        inputs['divider'] = divider
    brief = Brief(**inputs) if divider is None else DividerBrief(**inputs)
    if seed is None:
        seed = max(1, round(brief.available/3, 3))
    if type(seed) not in (int, float) or not 1 <= seed <= 500:
        raise ValueError
    python = preview_python(ROOT)
    if not python.is_file():
        return [text('Run ./install.sh --previews in the project terminal first.')]
    command = [python, '-m', 'dtp.redesign', name, '--seed', str(seed)]
    for key, value in inputs.items():
        command.extend(['--'+key.replace('_','-'), str(value)])
    try:
        proc = subprocess.run(command, cwd=ROOT, timeout=600, capture_output=True, text=True)
    except subprocess.SubprocessError:
        raise ValueError from None
    if proc.returncode not in (0, 1):
        raise ValueError
    result = json.loads(proc.stdout)
    content = [text(proc.stdout)]
    if result.get('comparison'):
        path = ROOT/'jobs'/name/'comparison.png'
        content.append({'type':'image', 'mimeType':'image/png',
                        'data':base64.b64encode(path.read_bytes()).decode()})
    return content


def screen(job, file='model.stl', **options):
    if (not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',job)
            or not re.fullmatch(r'[\w.-]+\.[sS][tT][lL]',file)):
        raise ValueError
    python = preview_python(ROOT)
    if not python.is_file():
        return [text('Run ./install.sh --previews in the project terminal first.')]
    command = [python,'-m','dtp.screen',job,'--file='+file]
    for key, value in options.items():
        if key in ('before','before_file') and isinstance(value,str):
            command.append('--'+key.replace('_','-')+'='+value)
            continue
        if key == 'crosscheck' and isinstance(value,bool):
            if value:
                command.append('--crosscheck')
            continue
        if key in ('tension','up') and isinstance(value,list) and len(value)==3:
            numbers = value
        elif key in ('minimum','line','spacing','angle'):
            numbers = [value]
        else:
            raise ValueError
        if not all(type(v) in (float,int) and math.isfinite(v) for v in numbers):
            raise ValueError
        command.extend(['--'+key,*map(str,numbers)])
    try:
        proc = subprocess.run(command,cwd=ROOT,timeout=180,capture_output=True,text=True)
    except subprocess.SubprocessError:
        raise ValueError from None
    if proc.returncode:
        reason = proc.stderr.split('error: ')[-1].strip() if proc.returncode == 2 else 'Analysis failed'
        return [text('Screen incomplete. '+reason[:300])]
    out = Path(proc.stdout.strip())
    report = json.loads((out/'screen.json').read_text())
    report['directory'] = str(out.relative_to(ROOT))
    return [text(json.dumps(report)), {'type':'image','mimeType':'image/png',
            'data':base64.b64encode((out/'screen.png').read_bytes()).decode()}]


def improve(name, mode, source=None, file='model.stl', **options):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}',name):
        raise ValueError
    python = preview_python(ROOT)
    command = [python,'-m','dtp.improve',name]
    if mode == 'bracket' and source is None and file == 'model.stl':
        allowed = {'layer','min_gain','access_radius','max_added'}
        command.append('--bracket')
    elif (mode == 'orientation' and isinstance(source,str)
          and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',source)
          and re.fullmatch(r'[\w.-]+\.[sS][tT][lL]',file)):
        allowed = {'layer','minimum'}
        command.extend(['--source',source,'--file='+file])
    else:
        raise ValueError
    for key,v in options.items():
        if key not in allowed or type(v) not in (int,float) or not 0 <= v <= 1e6:
            raise ValueError
        command.extend(['--'+key.replace('_','-'),str(v)])
    if not python.is_file():
        return [text('Run ./install.sh --previews in the project terminal first.')]
    try:
        proc = subprocess.run(command,cwd=ROOT,timeout=600,capture_output=True,text=True)
    except subprocess.SubprocessError:
        raise ValueError from None
    if proc.returncode not in (0,1):
        raise ValueError
    result = json.loads(proc.stdout)
    content = [text(proc.stdout)]
    if result.get('comparison'):
        path = ROOT/'jobs'/name/'comparison.png'
        content.append({'type':'image', 'mimeType':'image/png',
                        'data':base64.b64encode(path.read_bytes()).decode()})
    return content


def study_content(result):
    content = [text(json.dumps(result,allow_nan=False))]
    if result.get('measurement_guide'):
        from dtp.design import measurement_prompt
        content.append(text(result['measurement_guide']['heading']))
        picture = ROOT/'jobs'/result['job']/'measurements.png'
        content.append({'type':'image', 'mimeType':'image/png',
                        'data':base64.b64encode(picture.read_bytes()).decode()})
        content.append(text(measurement_prompt(result['measurement_guide'])))
    return content


def study(name, idea='', facts=None, build=False, resume=None, intent=None):
    if (not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',name) or type(build)!=bool
            or not isinstance(idea,str) or not isinstance(facts or {},dict)):
        raise ValueError
    if not build:
        from dtp import design
        result = design.run(name,idea,facts,resume=resume,intent=intent)
        return study_content(result)
    cmd = ['-m','dtp.design',name,'--facts',json.dumps(facts or {},allow_nan=False)]
    if intent is not None:
        cmd.extend(['--intent',json.dumps(intent,allow_nan=False)])
    if resume:
        cmd.extend(['--resume',resume])
    cmd.append('--build')
    cmd.extend(['--',idea])
    return offline_review(cmd,False)


def layer_study(job,plate,layers,xy,allowance):
    if (not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',job) or type(plate)!=int or not layers
            or any(type(i)!=int for i in layers) or len(xy)!=2
            or any(type(n) not in (int,float) or not math.isfinite(n) for n in [*xy,allowance])):
        raise ValueError
    return offline_review(['-m','dtp.layers',job,str(plate),*map(str,layers),
                           '--xy',*map(str,xy),'--allowance',str(allowance)],True)


def repair_study(name,source,max_divider=None,attempts=2,retry_fill=False):
    if (any(not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',v) for v in (name,source))
            or type(attempts)!=int or not 1<=attempts<=4):
        raise ValueError
    cmd = ['-m','dtp.repair',name,source,'--attempts',str(attempts)]
    if retry_fill is True:
        cmd.append('--retry-fill')
    if max_divider is not None:
        if type(max_divider) not in (int,float) or not .1<=max_divider<=500:
            raise ValueError
        cmd.extend(['--max-divider',str(max_divider)])
    return offline_review(cmd,False,timeout=600*attempts)


def offline_review(cmd, images, timeout=600):
    python = preview_python(ROOT)
    if not python.is_file():
        return [text('Run ./install.sh --previews first.')]
    try:
        proc = subprocess.run([python,*cmd],cwd=ROOT,timeout=timeout,capture_output=True,text=True)
    except subprocess.SubprocessError:
        raise ValueError from None
    if proc.returncode:
        for message in studio.EXPORT_MESSAGES.values():
            if message in proc.stderr:
                return [text(message)]
    if not images:
        result = json.loads(proc.stdout)
        content = [text(json.dumps(result))]
        if cmd[1]=='dtp.design':
            return study_content(result)
        if cmd[1]=='dtp.repair':
            for item in result['attempts']:
                if 'preview' in item:
                    file = ROOT/'jobs'/result['job']/(item['job']+'.png')
                    content.append({'type':'image','mimeType':'image/png',
                                    'data':base64.b64encode(file.read_bytes()).decode()})
        return content
    if proc.returncode:
        raise ValueError
    folder = Path(proc.stdout.strip())
    report = json.loads((folder/'layers.json').read_text())
    content = [text(json.dumps(dict(path=str(folder),pending=report['pending'],advisories=report.get('advisories',[]),
                      conditioning=report.get('conditioning'),quality=report['quality'])))]
    for file in list(report['artifacts'])[:4]:
        content.append({'type':'image','mimeType':'image/png',
                        'data':base64.b64encode((folder/file).read_bytes()).decode()})
    return content


def pattern_study(name,family=None,build=False,**options):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,32}',name) or type(build)!=bool:
        raise ValueError
    cmd = ['-m','dtp.patterns',name,family] if family else ['-m','dtp.forms',name]
    if family and family not in patterns.FAMILIES:
        raise ValueError
    for key,value in options.items():
        if key=='objective' and value in ('touch','material','capacity'):
            cmd.extend(['--objective',value])
            continue
        if key not in ('length','wall','gap','radius','radii','payload'):
            raise ValueError
        values = value if key in ('radii','payload') else [value]
        if not all(type(v) in (float,int) and math.isfinite(v) for v in values):
            raise ValueError
        cmd.extend(['--'+key,*map(str,values)])
    if build:
        cmd.append('--build-cad' if family else '--build')
    return offline_review(cmd,False)


def mechanics_tool(action, record=None, job=None, feature=None, lineage=None, facts=None, hypotheses=None, **numbers):
    def only(*allowed):
        given = dict(record=record,job=job,feature=feature,lineage=lineage,facts=facts,hypotheses=hypotheses,**numbers)
        if any(v is not None and k not in allowed for k,v in given.items()):
            raise ValueError
    if action in ('preflight','poses'):
        only('record')
        if not isinstance(record,dict):
            raise ValueError
        data = record if 'mechanics' in record else dict(schema=3,mechanics=record)
        if action == 'poses':
            return mechanics.compare(data['mechanics'])
        errors,notices,table = mechanics.review(data,lambda name: None,'preflight',ROOT)
        return dict(stage='preflight',complete=not errors,errors=errors,notices=notices,table=table,print_ready=False)
    if action == 'snap':
        only('opening','span','seated','clearance','sides')
        return mechanics.snap_motion(numbers.get('opening'),numbers.get('span'),numbers.get('seated'),
                                     numbers.get('clearance'),numbers.get('sides',2))
    if action == 'report':
        only('job')
        return mechanics.write_report(ROOT,job)
    if action == 'fail':
        only('job','feature','facts','hypotheses')
        if not isinstance(facts,list) or not isinstance(hypotheses or [],list):
            raise ValueError
        return mechanics.record_failure(ROOT,job,feature,facts,hypotheses or [])
    if action == 'failures':
        only('lineage')
        return mechanics.history(ROOT,lineage=lineage)
    raise ValueError


def call(name, args):
    if name == 'dtp_review':
        if set(args) != {'job','stage'} or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',args['job']):
            raise ValueError
        return [text(json.dumps(workflow.report(ROOT/'jobs'/args['job'],args['stage'])))]
    if name == 'dtp_mechanics':
        return [text(json.dumps(mechanics_tool(**args),allow_nan=False))]
    if name in ('dtp_patterns','dtp_forms'):
        if (name=='dtp_patterns')!=('family' in args):
            raise ValueError
        return pattern_study(**args)
    if name=='dtp_engineering':
        operations = dict(beam=engineering.beam,fit=engineering.fit,compare=engineering.compare,
                          archives=engineering.archive_cost)
        if 'root' in args['inputs']:
            raise ValueError
        return [text(json.dumps(operations[args['action']](**args['inputs']),allow_nan=False))]
    if name=='dtp_reference':
        if not all(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',args[k]) for k in ('name','source')):
            raise ValueError
        return offline_review(['-m','dtp.reference',args['name'],args['source']],False)
    if name=='dtp_path_view':
        from dtp import path_view
        return [text(str(path_view.run(**args)))]
    if name=='dtp_benchmark':
        from dtp import benchmark
        counts,errors = benchmark.run(phrasing=args.get('phrasing') is True)
        return [text(json.dumps(dict(counts=counts,failures=errors)))]
    if name=='dtp_orca_replay':
        from dtp import orca
        try:
            return [text(json.dumps(orca.replay(args['name']),allow_nan=False))]
        except (orca.zipfile.BadZipFile,orca.studio.ET.ParseError) as exc:
            raise ValueError('Invalid export') from exc
    if name=='dtp_replay_plate':
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',args['name']):
            raise ValueError
        return offline_review(['-m','dtp.mixed',args['name'],'--replay'],False)
    if name == 'dtp_mixed_plate':
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',args['name']) or not isinstance(args['objects'],dict):
            raise ValueError
        command = ['-m','dtp.mixed',args['name'],'--objects',json.dumps(args['objects'],allow_nan=False)]
        if args.get('prepare_only') is True:
            command.append('--prepare-only')
        return offline_review(command,False)
    if name == 'dtp_choices':
        return [text(json.dumps(choices.prompt(**args)))]
    if name == 'dtp_drying':
        return [text(json.dumps(drying.plan(**args)))]
    if name == 'dtp_repair':
        return repair_study(**args)
    if name == 'dtp_design':
        return study(**args)
    if name == 'dtp_layers':
        return layer_study(**args)
    if name == 'dtp_improve':
        return improve(**args)
    if name == 'dtp_find_job':
        return [text(json.dumps(find_jobs(args['query'])))]
    if name == 'dtp_screen':
        return screen(**args)
    if name == 'dtp_redesign':
        return redesign(**args)
    if name == 'dtp_quality':
        return [text(json.dumps(quality.plan(**args)))]
    if name == 'dtp_rank':
        return [text(json.dumps(quality.compare(**args)))]
    if name == 'dtp_experiment':
        return experiment(**args)
    if name == 'dtp_compare':
        return comparison(**args)
    if not isinstance(args, dict) or set(args) - ({'name'} if name == 'dtp_demo' else set()):
        raise ValueError
    if name == 'dtp_doctor':
        return [text(json.dumps(local.doctor(ROOT) | onboard.diagnostics(ROOT)))]
    if name == 'dtp_guide':
        return [text((ROOT / doc).read_text()) for doc in ('AGENTS.md', 'docs/engineering-v1.md', 'docs/mechanics.md', 'docs/experiments.md', 'docs/quality.md', 'docs/repair.md', 'docs/offline.md')]
    if name == 'dtp_demo':
        result = demo.run(ROOT, args.get('name', 'organizer'))
        job = ROOT / 'jobs' / result['job']
        return [text(json.dumps(result)), text((job / 'report.md').read_text()),
                text((job / 'brief.md').read_text()),
                {'type': 'image', 'mimeType': 'image/png',
                 'data': base64.b64encode((job / 'model.png').read_bytes()).decode()}]
    raise ValueError


def reply(request):
    method = request.get('method')
    params = request.get('params') or {}
    response = dict(jsonrpc='2.0', id=request['id'])
    if method == 'initialize':
        v = params.get('protocolVersion')
        supported = ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25')
        result = dict(protocolVersion=v if v in supported else supported[-1],
                      instructions=choices.INSTRUCTIONS, capabilities=dict(tools={}), serverInfo=dict(name='design-to-print', version='1.0'))
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = dict(tools=TOOLS)
    elif method == 'tools/call':
        try:
            result = dict(content=call(params['name'], params.get('arguments', {})))
        except (OSError, ValueError, TypeError, KeyError):
            result = dict(isError=True, content=[text('Check tool arguments, local setup and demo files.')])
    else:
        return response | dict(error=dict(code=-32601, message='Method not found'))
    return response | dict(result=result)


def serve():
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if isinstance(request, dict) and 'id' not in request:
                continue
            response = reply(request)
        except (ValueError, KeyError, TypeError, AttributeError):
            response = dict(jsonrpc='2.0', id=None, error=dict(code=-32600, message='Invalid request'))
        print(json.dumps(response), flush=True)


def bambu(npx):
    path = ROOT / 'local/connection.json'
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError
    env = os.environ.copy()
    env['PATH'] = str(Path(npx).parent) + os.pathsep + os.defpath + os.pathsep + env.get('PATH', '')
    if path.exists():
        if path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid():
            raise ValueError
        data = json.loads(path.read_text())
        if set(data) != {'BAMBU_MODEL', 'PRINTER_HOST', 'BAMBU_SERIAL', 'BAMBU_TOKEN'}:
            raise ValueError
        if data['BAMBU_MODEL'] != onboard.model_id(ROOT):
            raise ValueError
        env.update(data)
    os.chdir(ROOT / 'local')
    os.execve(npx, [npx, '-y', onboard.PACKAGE], env)


if __name__ == '__main__':
    if sys.argv[1:] == ['design-to-print']:
        serve()
    elif len(sys.argv) == 3 and sys.argv[1] == 'bambu-printer':
        try:
            bambu(sys.argv[2])
        except (OSError, ValueError, TypeError, KeyError):
            raise SystemExit('Check npx, profile and private connection file permissions.') from None
    else:
        raise SystemExit('Use the setup wizard to register this client bridge.')
