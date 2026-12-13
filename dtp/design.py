"""Turn a short description and assistant-extracted facts into a private design study."""
import argparse
from dataclasses import asdict
import json
import math
import re
import subprocess

import workflow
from . import quality, redesign, mesh, choices, intent as features
from .paths import ROOT, SYSTEM
from .organizer import Brief, DividerBrief
from .vessel import Cup

DIMENSIONS = ('length','width','height','wall','floor','side_min','center_min','span',
              'opening_min','wall_min','depth_min')
LABELS = {'centre':'center_min','middle':'center_min','center':'center_min','side':'side_min','diameter':'span',
          'opening':'opening_min','depth':'depth_min','bottom':'floor'}
UNITS = {'mm':1,'cm':10,'in':25.4}
VALUE = r'(\d+(?:\.\d+)?)'
UNIT = r'\s*(mm|cm|in)\b'


# Fixed letters keep partial answers unambiguous when a study resumes.
GUIDES = {
    'tray': {'A': 'length', 'B': 'width', 'C': 'height', 'D': 'side_min', 'E': 'center_min'},
    'cup': {'A': 'span', 'B': 'height'},
    'faceplate': {'A': 'mounting_centres', 'B': 'shaft_diameter', 'C': 'rear_clearance'},
}


MEASUREMENT_LABELS = {
    'length': 'From the left outside edge to the right outside edge',
    'width': 'From the front outside edge to the back outside edge',
    'height': 'From the bottom of the base to the top of the rim',
    'side_min': 'Smallest width you need between the inside walls of each side pocket',
    'center_min': 'Smallest width you need between the inside walls of the middle pocket',
    'span': 'Across the middle of the cup, from one outside edge to the other',
    'mounting_centres': 'From the center of one screw hole to the center of the other',
    'shaft_diameter': 'Across the gray circle through its center, edge to edge',
    'rear_clearance': 'From the back of the green plate to the nearest surface behind it',
}


def measurement_table(guide):
    rows = ['| Letter | What to measure |', '|---|---|']
    rows.extend(f'| {letter} | {label} |' for letter,label in guide['labels'].items())
    return '\n'.join(rows)


def measurement_guide(pattern, requirements):
    fields = GUIDES['cup' if pattern == 'square-cup' else pattern]
    missing = {letter: key for letter,key in fields.items() if key not in requirements
               and not (key == 'height' and 'depth_min' in requirements)}
    if missing:
        titles = {'tray':'Tray and pockets', 'cup':'Round cup', 'square-cup':'Square cup',
                  'faceplate':'Plate, holes and space behind the plate'}
        symbols = {'maximum':'≤', 'minimum':'≥', 'nominal':'='}
        known = []
        for letter,key in fields.items():
            if key in requirements:
                row = requirements[key]
                if not row.get('conflicts'):
                    known.append(f"{letter} {symbols[row['relation']]} {row['mm']:g} mm")
        if 'depth_min' in requirements and 'height' not in requirements:
            known.append(f"inside depth ≥ {requirements['depth_min']['mm']:g} mm")
        return dict(pattern=pattern, image='measurements.png', missing=missing, known=known,
                    heading='Please give the missing sizes in millimetres.\n\n### 1. '+titles[pattern],
                    labels={letter: MEASUREMENT_LABELS[key] for letter,key in fields.items()},
                    reply='\n'.join(f'{letter} =' for letter in missing))


def measurement_prompt(guide):
    parts = [measurement_table(guide)]
    if guide['known']:
        parts.append('Already recorded — ' + ', '.join(guide['known']) + '.')
    parts.extend(["Copy this template and use `?` for anything you can't measure.",
                  '```text\n' + guide['reply'] + '\n```'])
    return '\n\n'.join(parts)


def intake(idea, facts=None, photos=(), intent=None):
    if facts is not None and not isinstance(facts,dict):
        raise ValueError('Provide a mapping of named facts')
    if not isinstance(idea,str) or not (idea.strip() or photos):
        raise ValueError('Describe the object or attach a reference')
    text = idea.lower()
    # Normalize common variants before matching. Keep the original brief in the record.
    text = re.sub(r'\b(millimet(?:er|re)s?|centimet(?:er|re)s?|inches|inch)\b',
                  lambda m: {'mi':'mm','ce':'cm','in':'in'}[m[0][:2]], text)
    text = re.sub(r'(?<=\d)\s*(mm|cm|in)\s*(?:x|×|by)\s*(?=\d)', r' \1 by ', text)
    faceplate = re.search(r'\bface[ -]?plate',text)
    dimensions = DIMENSIONS + (tuple(GUIDES['faceplate'].values()) if faceplate else ())
    requirements, questions = {}, []
    def add(key, number, unit, source, confidence):
        if key not in dimensions or unit not in UNITS or type(number) not in (int,float):
            raise ValueError('Unknown dimension or unit')
        mm = round(number*UNITS[unit],9)
        if not 0 < mm <= 500 or round(mm,3) != mm:
            raise ValueError('Use positive dimensions up to 500 mm on a 0.001 mm grid')
        row = dict(id=key,value=number,unit=unit,mm=mm,source=source,confidence=confidence,
                   relation='minimum' if key.endswith('_min') else 'nominal',
                   datum='bed Z=0' if key in ('height','floor','depth_min') else 'section span',
                   tolerance_mm=None,verify='CAD stages and independent mesh sections')
        if key in requirements:
            if mm != requirements[key]['mm']:
                requirements[key].setdefault('conflicts',[]).append(row)
                questions.append('Resolve conflicting dimensions for '+key)
        else:
            requirements[key] = row

    covered = []
    for m in re.finditer(VALUE+UNIT+r' by '+VALUE+UNIT+r'(?: by '+VALUE+UNIT+r')?',text):
        covered.append(m.span())
        for key,i in zip(('length','width','height'),(1,3,5)):
            if m[i]:
                add(key,float(m[i]),m[i+1],m[0],'user')
    for match in re.finditer(VALUE+r'\s*(?:[x×]|by)\s*'+VALUE+r'(?:\s*(?:[x×]|by)\s*'+VALUE+r')?'+UNIT,text):
        if any(a <= match.start() < b for a,b in covered):
            continue
        covered.append(match.span())
        for key,val in zip(('length','width','height'),match.groups()[:3]):
            if val:
                add(key,float(val),match[4],match[0],'user')
    names = '|'.join((*dimensions,*LABELS))
    for m in re.finditer(r'\b('+names+r')\b(?: pockets?| openings?| compartments?)?(?: needs? at least| needs?| is| of| at least|[:= ])*'+VALUE+UNIT,text):
        covered.append(m.span())
        add(LABELS.get(m[1],m[1]),float(m[2]),m[3],m[0],'user')
    reverse = LABELS | {'long':'length','wide':'width','tall':'height','high':'height','deep':'depth_min','walls':'wall','sides':'side_min','across':'span'}
    for m in re.finditer(VALUE+UNIT+r'\s+(?:thick |each )?('+ '|'.join((*dimensions,*reverse))+r')\b',text):
        if not any(a<=m.start()<b for a,b in covered):
            covered.append(m.span())
            add(reverse.get(m[3],m[3]),float(m[1]),m[2],m[0],'user')
    for key,v in (facts or {}).items():
        if isinstance(v,dict):
            if not isinstance(v.get('source'),str) or not v['source'].strip():
                raise ValueError('Identify the source of each extracted dimension')
            add(key,v['value'],v['unit'],v['source'],v.get('confidence','user'))
        else:
            add(key,v,'mm','structured brief','user')
    for m in re.finditer(VALUE+UNIT,text):
        if not any(a<=m.start()<b for a,b in covered) and not any(
                k in (facts or {}) and row['mm']==round(float(m[1])*UNITS[m[2]],9)
                for k,row in requirements.items()):
            questions.append('Identify the feature for '+m[0])
    family = guide = None
    if faceplate:
        guide = measurement_guide('faceplate', requirements)
        questions.append('Review the faceplate layout manually before modeling.')
        if not photos:
            questions.append('Please include a straight-on photo with a ruler flat against the plate.')
    elif re.search(r'\b(cup|pen pot|pencil pot|pen holder|pencil holder)\b',text):
        family = 'cup'
    elif re.search(r'\b(tray|organi[sz]er)\b',text):
        family = 'tray'
    else:
        questions.append('What should the object hold or do, and where must it fit?')
    if re.search(r'\b(assembly|hinge[ds]?|slides? into|attaches? to|clips? onto|bolts? to|mates? with|fits? around|fits? over|fits? onto)\b',text):
        questions.append('Define the mating part, measured travel, clearance and retention for a coupon.')
    if re.search(r'\b(replica|replicate|exact copy|snap|mount|mating|screw|press fit|lid|clip)\b',text):
        questions.append('Identify measured interfaces, datums and clearances before modeling. Supply scale for a replica.')
    intent = features.extract(text,intent)
    if family=='tray':
        questions.extend(features.blockers(intent,'tray-v1'))
    if re.search(r'\b(no|not|without|avoid|except) (?:a )?(?:round|square|fixed|dividers?)\b',text):
        questions.append('Resolve excluded geometry before choosing a pattern.')
    studies = [key for key,pattern in {
        'enclosure':r'enclosures?|case with (?:a )?lid|removable lid',
        'slide':r'rails?|slides?|sliding|slide-in',
        'snap':r'latches?|snap(?:[ -]fit)?s?',
        'adapter':r'adapters?|mounting plates?',
        'bracket':r'brackets?',
        'cables':r'cable (?:clips?|organi[sz]ers?|combs?)'
    }.items() if re.search(r'\b(?:'+pattern+r')\b',text)]
    if studies or re.search(r'\b(enclosures?|adapters?|brackets?|snap[- ]fits?|slide[- ]in|sliding|rails?|fasteners?|mounting|hinges?|cable clips?)\b',text):
        questions.append('Identify the mating faces, load direction, travel and measured limits. Plan a full-scale joint trial.')
    if re.search(r'\b(two|four|five|six|[024-9]|[1-9]\d+)[ -](pocket|compartment)s?\b',text):
        questions.append('Resolve the pocket count before using a symmetric three-pocket pattern.')
    if family == 'cup' and 'round' in text and 'square' in text and ' or ' not in text:
        questions.append('Choose one outside shape or explicitly allow both.')
    if family:
        fields = ('length','width','side_min','center_min') if family=='tray' else ('span',)
        pattern = 'square-cup' if family == 'cup' and 'square' in text else family
        allowed = {*fields,'wall','wall_min','height','floor','depth_min'}
        if family=='cup':
            allowed.add('opening_min')
        if set(requirements)-allowed:
            questions.append('Resolve dimensions outside this pattern: '+', '.join(sorted(set(requirements)-allowed)))
        if family=='tray' and not re.search(r'\b(three|3)[ -](?:pocket|compartment)',text):
            questions.append('Confirm three pockets with equal side openings.')
    if re.search(r'fit(?:s)? (?:in |within )?|maximum|at most',text):
        for key in ('length','width','height','span'):
            if key in requirements and re.search(r'[×x]|\bby\b',requirements[key]['source']):
                requirements[key]['relation'] = 'maximum'
    if family:
        guide = measurement_guide(pattern, requirements)
    if guide:
        questions.insert(0, 'Enter '+', '.join(guide['missing'])+' in millimetres. Use ? for unknown sizes.')
    return dict(measurement_guide=guide,idea=idea,intent=intent,photos=list(photos),family=family,requirements=requirements,study_patterns=studies,
                questions=questions,quality=quality.plan(idea or 'Photo reference'),
                objective='material' if re.search('less material|little material|lightweight|minimi[sz]e material',text)
                else 'capacity',print_ready=False)


def strategy(record):
    if record['questions']:
        return dict(status='needs_input',questions=record['questions'],options=[],
                    measurement_guide=record.get('measurement_guide'))
    d = {k:v['mm'] for k,v in record['requirements'].items()}
    floor = d.get('floor',3)
    height = d.get('height',round(d.get('depth_min',0)+floor,3))
    lower = d.get('wall_min',2)
    wall = d.get('wall',max(3,lower))
    options = []
    if min([wall,floor,lower,*d.values()])<1 or height>500:
        return dict(status='unsupported',reason='Dimensions outside pattern range',options=[])
    if round(height-floor,3) < d.get('depth_min',1) or ('wall_min' in d and wall < lower):
        return dict(status='infeasible',reason='Depth or wall below specified minimum',options=[])
    text = record['idea'].lower()
    if record['family']=='tray':
        for w in dict.fromkeys([wall] if 'wall' in d else [wall,lower]):
            if d['width']-2*w<1:
                options.append(dict(pattern='tray-v1',feasible=False,wall=w,reason='No front-to-back clearance'))
                continue
            b = Brief(d['length'],d['width'],height,w,floor,d['side_min'],d['center_min'])
            deficit = round(b.center_min-b.largest_center,3)
            options.append(dict(pattern='tray-v1',parameters=asdict(b),shortfall_mm=max(0,deficit),
                                feasible=deficit<=0,volume_mm3=b.length*b.width*height-b.available*b.cut_area,
                                tradeoff='Thicker dividers reduce clear space. Check rim feel and bending.'))
        options.append(dict(pattern='removable',feasible=False,reason='Extra parts and unverified retention fit'))
    else:
        for shape in ('round','square'):
            if not re.search(r'round or square|square or round',text) and (('round' in text or 'diameter' in text) and shape!='round'
                    or 'square' in text and shape!='square'):
                options.append(dict(pattern=shape,feasible=False,reason='Shape conflicts with brief'))
                continue
            w = wall if 'wall' in d else max(lower,min(wall,math.floor((d['span']-d.get('opening_min',5))*500+1e-8)/1000))
            gap = round(max(d.get('opening_min',5),5)+2*w-d['span'],3)
            if gap>0:
                options.append(dict(pattern=shape,feasible=False,shortfall_mm=gap))
                continue
            if max(d['span'],height,w,floor)>300:
                options.append(dict(pattern=shape,feasible=False,reason='Exceeds 300 mm cup pattern range'))
                continue
            cup = Cup(shape,d['span'],height,w,floor)
            options.append(dict(pattern='cup-v1',parameters=asdict(cup),feasible=True,
                                volume_mm3=cup.volumes[-1],capacity_mm3=(height-floor)*cup.inside**2*
                                (1 if shape=='square' else math.pi/4),
                                tradeoff='Round uses less material. Square gives more capacity and a corner to hide the seam.'))
    rejected = []
    for option in options:
        if option['feasible']:
            reasons = features.blockers(record['intent'],option['pattern'],option['parameters'].get('shape'))
            if reasons:
                option.update(feasible=False,reason=' '.join(reasons))
                rejected.extend(reasons)
    viable = [o for o in options if o['feasible']]
    if rejected and not viable:
        return dict(status='needs_input',questions=list(dict.fromkeys(rejected)),options=options)
    if not viable:
        return dict(status='infeasible',options=options,reason='No feasible pattern. Review shape constraints and shortfall in mm.')
    def cost(o):
        if record['objective']=='material':
            return o['volume_mm3']
        return -o.get('capacity_mm3',-o['volume_mm3'])
    winner = min(viable,key=cost)
    return dict(status='planned',options=options,selected=winner,
                reason=('Lowest nominal material volume' if record['objective']=='material' else 'Largest clear capacity')
                       +' among feasible standalone options. Physical performance remains untested.',
                objective=record['objective'],choices='Upright, open top, visible front, touch rim, rear seam trial. '
                'Check bed contact, top edges and stability. Unspecified floor 3 mm and wall range 2–3 mm are design choices.')


def run(name,idea='',facts=None,photos=(),build=False,resume=None,intent=None):
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',name):
        raise ValueError('Use a simple new study name')
    job = ROOT/'jobs'/name
    supplied = facts or {}
    if resume:
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',resume):
            raise ValueError('Use a saved study name')
        parent = job.with_name(resume)
        if parent.is_symlink() or job.parent.is_symlink():
            raise ValueError('Use a private study')
        previous = json.loads((parent/'study.json').read_text())
        for filename in ('brief.md','requirements.json','candidates.json'):
            if workflow.digest(parent/filename)!=previous['files'][filename]:
                raise ValueError('Study changed. Reconcile edited brief before continuing.')
        old = json.loads((parent/'requirements.json').read_text())
        intent = features.merge(old.get('intent'),intent)
        idea = (old['idea']+' '+idea).strip()
        for ref in old['photos']:
            if workflow.digest(parent/ref['file'])!=ref['sha256']:
                raise ValueError('Reference changed')
        photos = [resume+'/'+ref['file'] for ref in old['photos']]+list(photos)
        facts = dict(previous['facts'])
        for key,v in supplied.items():
            if key in facts and facts[key]!=v:
                raise ValueError('Conflicting saved fact '+key)
            facts[key] = v
    workflow.init(job)
    refs = []
    for filename in photos:
        path = ROOT/'jobs'/filename
        if (not path.resolve().is_relative_to((ROOT/'jobs').resolve()) or
                path.suffix.lower() not in ('.png','.jpg','.jpeg') or not path.is_file()):
            raise ValueError('Use a reference image within jobs/')
        copy = job/f'reference-{len(refs)}{path.suffix.lower()}'
        copy.write_bytes(path.read_bytes())
        refs.append(dict(file=copy.name,sha256=workflow.digest(copy),scale='unverified'))
    record = intake(idea,facts,refs,intent)
    redesign.write(job/'requirements.json',record)
    plan = strategy(record)
    plan['intent'] = record['intent']
    redesign.write(job/'candidates.json',plan)
    guide = plan.get('measurement_guide')
    if guide:
        picture = SYSTEM/'docs'/f"measure-{guide['pattern']}.png"
        (job/guide['image']).write_bytes(picture.read_bytes())
        plan_intro = [*plan['questions'][1:], '\n' + guide['heading'] + '\n\n'
                      '![Illustrative measurements](measurements.png)\n\n' + measurement_prompt(guide) + '\n']
    else:
        plan_intro = plan.get('questions',[])
    lines = ['# Design study',idea,*plan_intro,plan.get('choices',''),
             *(k.title()+' — '+', '.join(v) for k,v in record['intent'].items() if v),
             '| Feature | mm | Relation | Source | Confidence |','|---|---|---|---|---|']
    for r in record['requirements'].values():
        lines.append('| {id} | {mm} | {relation} | {source} | {confidence} |'.format(**r))
    (job/'brief.md').write_text('\n'.join(lines)+'\n')
    redesign.write(job/'study.json',dict(parent=resume,facts=facts or {},files={
        k:workflow.digest(job/k) for k in ('brief.md','requirements.json','candidates.json')}))
    result = dict(job=name,print_ready=False,**plan)
    if build and plan['status']=='planned':
        choice = plan['selected']
        args = choice['parameters']
        try:
            if choice['pattern']=='tray-v1':
                # Preserve a user-specified wall everywhere. Independent internal
                # thickness is available only when the strategy chose the wall.
                b = (Brief(**args) if 'wall' in record['requirements'] else
                     DividerBrief(**args,divider=args['wall']))
                trial = redesign.run(name+'-tray',b,seed=max(1,round(b.available/3,3)))
                result.update(status=trial['status'],study=trial['job'],reason=trial['reason'])
                if trial.get('selected'):
                    result['revision'] = trial['selected']
            else:
                part = job.with_name(name+'-r1')
                workflow.init(part)
                (part/'brief.md').write_bytes((job/'brief.md').read_bytes())
                redesign.write(part/'requirements.json',record)
                cup = Cup(**args)
                obs = cup.build(part)
                check = mesh.checked((part/'model.stl').read_bytes(),budget=1500000)
                redesign.write(part/'mesh.json',check)
                if check['errors']:
                    raise ValueError(str(check['errors']))
                review = json.loads((part/'review.json').read_text())
                review.update(revision=part.name,fit_plan=dict(kind='standalone',interfaces=[]),
                              design_record=dict(revision=part.name,files={
                                  p.name:workflow.digest(p) for p in part.iterdir() if p.name!='review.json'}))
                redesign.write(part/'review.json',review)
                result.update(status='geometry_verified',revision=part.name,opening_mm=obs['opening_mm'])
        except (OSError,subprocess.SubprocessError,ImportError) as exc:
            result.update(status='tool_failure',reason=str(exc))
        except (ValueError,KeyError,TypeError) as exc:
            result.update(status='verification_failed',reason=str(exc))
    result['study_patterns'] = record['study_patterns']
    result['next_step'] = choices.prompt({'needs_input':'brief','geometry_verified':'geometry',
                                          'planned':'design'}.get(result['status'],'review'))
    if guide:
        question = plan['questions'][0]
        result['next_step'] = dict(questions=[dict(title=question)],fallback=plan_intro[-1].strip(),authorization=False)
    summary = ['# Design decision',idea,result['status'],result.get('reason',''),*plan_intro]
    for option in result['options']:
        summary.append('- '+option['pattern']+' '+str(option.get('parameters',''))+' — '+
                       option.get('reason',option.get('tradeoff',''))+
                       (f" Short by {option['shortfall_mm']:g} mm." if option.get('shortfall_mm') else ''))
    summary.extend([plan.get('choices',''),'Review surface finish, stability and actual toolpaths before printing.'])
    (job/'report.md').write_text('\n\n'.join(summary)+'\n')
    redesign.write(job/'result.json',result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('idea',nargs='?',default='')
    parser.add_argument('--resume')
    parser.add_argument('--facts',type=json.loads)
    parser.add_argument('--intent',type=json.loads)
    parser.add_argument('--photos',nargs='+',default=[])
    parser.add_argument('--build',action='store_true',help='Use only after checking extracted constraints')
    try:
        result = run(**vars(parser.parse_args()))
        print(json.dumps(result,indent=2))
        raise SystemExit(int(result['status'] not in ('planned','geometry_verified')))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.error(str(exc))
