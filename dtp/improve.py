"""Measure and compare isolated corrections. No edits to source jobs or printer settings."""
import argparse
from dataclasses import asdict
import json
import re
import subprocess

from shapely.errors import GEOSException

import workflow
from . import bracket, mechanics, mesh, quality, screen
from .paths import ROOT
from .redesign import write
from .support import oriented, stack, triangles

LIMITS = ['Geometric estimates only. No sliced paths, support settings or physical trials verified.',
          'Resolve the load case, material, mating dimensions and access before using a real part.']


def fresh(name):
    if not isinstance(name,str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,80}',name):
        raise ValueError('Choose a simple new study name')
    path = ROOT/'jobs'/name
    workflow.init(path)
    review = json.loads((path/'review.json').read_text())
    review.update(revision=name, limitations=LIMITS, fit_plan=dict(kind='assembly', interfaces=[
        dict(name='Unverified interfaces',scale=1,spec='brief.md',dimensions='pending')]))
    write(path/'review.json',review)
    return path


def assess(job, layer, minimum=None, before=None):
    out = screen.run(job.name,minimum=minimum,before=before)
    report = json.loads((out/'screen.json').read_text())
    if report['sha256'] != workflow.digest(job/'model.stl'):
        raise ValueError('Screen no longer matches export')
    profile = stack(triangles((job/'model.stl').read_bytes()),layer)
    write(job/'sections.json',profile)
    review = json.loads((job/'review.json').read_text())
    review['screen_report'] = str((out/'screen.json').relative_to(job))
    review['correction_record'] = dict(revision=job.name, files={
        path.name:workflow.digest(path) for path in sorted(job.iterdir())
        if path.is_file() and not path.is_symlink() and path.name not in ('brief.md','review.json')})
    write(job/'review.json',review)
    row = report['orientations']['candidates'][0]
    return report, dict(job=job.name, mesh_sha256=report['sha256'], screen=review['screen_report'],
                        contact_mm2=row['contact_mm2'], projected_mm2=row['projected_down_mm2'],
                        stable=not row['warnings'], exposed_sections=len(profile['exposed']),
                        peak_exposed_mm2=profile['peak_exposed_mm2'], interval_mm=layer,
                        sampled_minimum_mm=report['thickness']['minimum_mm'])


def compare_brackets(rows, constraints):
    candidates = []
    for row in rows:
        def test(condition, evidence):
            return dict(value='pass' if condition else 'fail', evidence=evidence)
        gain = row['section_gain_mm2']
        checks = dict(
            section=test(gain >= constraints.min_gain-1e-6,'measurements.json'),
            budget=test(row['added_mm3'] <= constraints.max_added+1e-6,'model-stages.json'),
            access=test(row['access_radius_mm'] >= constraints.access_radius,'measurements.json'),
            contact=test(row['stable'],row['screen']),
            layer_overlap=test(not row['exposed_sections'],'sections.json'),
            wall=test((row['sampled_minimum_mm'] or 0) >= 4-.001,row['screen']))
        metrics = dict(flagged_turn_deg=dict(value=row['flagged_turn_deg'],evidence=row['screen']),
                       added_mm3=dict(value=row['added_mm3'],evidence='model-stages.json'))
        candidates.append(dict(name=row['job'],checks=checks,metrics=metrics))
    return quality.compare(list(checks),list(metrics),candidates)


def bracket_study(summary, result, limits, layer):
    result.update(mode='bracket', constraints=asdict(limits), source_sha256=bracket.SOURCE)
    brief = (ROOT/'examples/bracket/brief.md').read_text().partition('Practice identifying')[2]
    brief = ('# Bracket geometry study\n\nPractice identifying'+brief+
             '\nOnly the interior root is free. Keep the 4 mm base on the bed with +Z up. '
             'Driver radius and required section gain are example assumptions. '
             'Material, service conditions and physical fit unknown. See requirements.json.\n')
    (summary/'brief.md').write_text(brief)
    write(summary/'requirements.json',asdict(limits))
    queue = [('original',0)]
    while queue:
        kind,size = queue.pop(0)
        job = fresh(summary.name+'-'+kind)
        (job/'brief.md').write_text(brief+f'\nCandidate {kind}, root size {size:g} mm.\n')
        write(job/'requirements.json',asdict(limits))
        write(job/'prediction.json',dict(kind=kind, size_mm=size, section_gain_mm2=(
              bracket.expected(kind,size)['volumes'][-1]-bracket.BASE_VOLUME)/48))
        measured = bracket.build(job,kind,size)
        report,row = assess(job,layer,before=summary.name+'-original' if kind!='original' else None)
        if measured['mesh']['sha256'] != report['sha256']:
            raise ValueError('Mesh changed during the study')
        edges = json.loads((job/row['screen']).with_name('roots.json').read_text())
        row.update(kind=kind, size_mm=size, added_mm3=max(0.,measured['cad_mm3']-bracket.BASE_VOLUME),
                   section_gain_mm2=measured['section_gain_mm2'],access_radius_mm=measured['access_radius_mm'],
                   flagged_turn_deg=max((e['turn_deg'] for e in edges),default=0.))
        result['candidates'].append(row)
        if kind == 'original':
            result['proposals'] = report['proposals']
            queue = bracket.options(report,limits)
            if not queue:
                result.update(status='blocked',reason='No admissible root treatment for this finding, gain and access envelope.')
                return
        write(summary/'result.json',result)
    ranking = compare_brackets(result['candidates'],limits)
    result['ranking'] = ranking
    if ranking['preferred']:
        result.update(status='compared', preferred=ranking['preferred'],
                      reason='Among feasible layouts, minimize flagged inside turn first, then added CAD volume.')
    else:
        result.update(status='blocked',reason='No tested candidate met all geometric limits.')
    from .bracket_view import render
    render(summary,result)
    result['comparison'] = 'comparison.png'


def reorient(summary, result, source, file, layer, minimum):
    path = screen.source_path(source,file)
    data = path.read_bytes()
    result.update(mode='orientation',source_job=source,source_file=file,design_minimum_mm=minimum)
    base = fresh(summary.name+'-original')
    (base/'model.stl').write_bytes(data)
    note = ('# Build orientation study\n\nRigid rotations only. Input units assumed mm. '
            'Check protected faces, assembly, loads, material, finish and physical trials separately.\n')
    for folder in (summary,base):
        (folder/'brief.md').write_text(note)
    report, original = assess(base,layer,minimum)
    original['up'] = '+Z'
    result['source_sha256'] = report['sha256']
    result['proposals'] = report['proposals']
    result['candidates'].append(original)
    if report['thickness'].get('design',{}).get('below_samples'):
        result.update(status='blocked',reason='Rotation cannot fix a wall below the specified design minimum. '
                      'Review the measured location and change only a free CAD dimension.')
        return
    if not report['orientations']['shortlist']:
        result.update(status='blocked',reason='No stable planar bed contact among tested directions.')
        return
    if '+Z' in report['orientations']['shortlist']:
        result.update(status='unchanged',reason='Current direction already shares the best screen result.')
        return
    for i,proposal in enumerate(p for p in report['proposals'] if p['action']=='reorient'):
        pose = next(r for r in report['orientations']['candidates'] if r['up']==proposal['up'])
        job = fresh(f'{summary.name}-pose{i+1}')
        (job/'brief.md').write_text(note+f"\nOriginal axis pointing up: {pose['up']}.\n")
        write(job/'transform.json',pose)
        export = oriented(data,pose)
        (job/'model.stl').write_bytes(export)
        volume = report['topology']['signed_mm3']
        check = mesh.inspect(export,pose['size_mm'],.0001,volume,max(.0001,volume*1e-5))
        if check['errors']:
            raise ValueError('The rigid export failed independent mesh checks')
        new,row = assess(job,layer,minimum)
        if new['sha256'] != check['sha256'] or abs(row['contact_mm2']-pose['contact_mm2']) > .001:
            raise ValueError('Export or bed contact changed unexpectedly')
        row['up'] = proposal['up']
        result['candidates'].append(row)
    if workflow.digest(path) != report['sha256']:
        raise ValueError('Source changed during comparison')
    def key(row):
        return (round(row['peak_exposed_mm2'],5),row['exposed_sections'],
                round(row['projected_mm2'],5),-round(row['contact_mm2'],5))
    stable = [r for r in result['candidates'] if r['stable']]
    if not stable:
        result.update(status='blocked',reason='Re-export could not reproduce a stable candidate.')
        return
    best = min(stable,key=key)
    if best is original:
        result.update(status='unchanged',reason='No verified improvement after adjacent section checks.')
    else:
        result.update(status='compared',preferred=[r['job'] for r in stable if key(r)==key(best)],
                      reason='Compare stable poses by peak exposed area, affected sections, downward projection and contact.')
        from .bracket_view import orientation
        orientation(summary,result)
        result['comparison'] = 'comparison.png'


def mechanical(result, source, file):
    """Add force alignment when the source job records loaded features. Geometry-only studies are unchanged."""
    try:
        _, record = mechanics.functional(ROOT/'jobs'/source)
    except (OSError, ValueError):
        return
    turned = mechanics.IDENTITY
    for item in record.get('objects') or []:
        if isinstance(item,dict) and item.get('export')==file and item.get('mesh')!=file:
            turned = mechanics.proper(item['export_rotation'])
    rotations = {}
    for row in result['candidates']:
        path = ROOT/'jobs'/row['job']/'transform.json'
        matrix = json.loads(path.read_text())['rotation'] if path.is_file() else mechanics.IDENTITY
        rotations[row['job']] = mechanics.compose(matrix,turned)
    table = mechanics.study(record,rotations)
    result['mechanics'] = table
    blocked = {job:entry['conflicts'] for job,entry in table['candidates'].items()
               if entry['exported'] and entry['conflicts']}
    keep = [job for job in result.get('preferred',[]) if job not in blocked]
    favoured = result.get('preferred') or [result['candidates'][0]['job']]
    if result['status'] in ('compared','unchanged') and not [job for job in favoured if job not in blocked]:
        result.pop('preferred',None)
        result.pop('comparison',None)
        detail = ' | '.join(f"{job}: {'; '.join(blocked[job])}" for job in favoured)
        result.update(status='conflict',reason='The geometrically favoured pose puts critical tension across layers — '
                      +detail+'. Compare the tilted candidates with supports, a side pose or a split per docs/mechanics.md.')
    elif 'preferred' in result:
        result['preferred'] = keep


def run(name, *, source=None, file='model.stl', layer=.2, minimum=None, limits=None):
    if (source is None)==(limits is None):
        raise ValueError('Choose a source job or the bundled bracket exercise')
    if not .01 <= layer <= 2:
        raise ValueError('Use a section interval from 0.01 to 2 mm')
    if source is not None:
        screen.source_path(source,file)
    elif minimum is not None or file!='model.stl':
        raise ValueError('The bracket exercise has fixed inputs')
    if len(name)>61:
        raise ValueError('Study name too long')
    summary = fresh(name)
    result = dict(job=name,status='building',candidates=[],interval_mm=layer,
                  print_ready=False,limitations=LIMITS)
    write(summary/'result.json',result)
    try:
        if source is not None:
            reorient(summary,result,source,file,layer,minimum)
            mechanical(result,source,file)
        else:
            bracket_study(summary,result,limits,layer)
    except (OSError,ValueError,TypeError,KeyError,subprocess.SubprocessError,GEOSException,KeyboardInterrupt) as exc:
        result.pop('preferred',None)
        result.update(status='incomplete',reason=f'{type(exc).__name__}: {exc}'[:350])
    write(summary/'result.json',result)
    lines = ['# Correction study','',result['reason'],'',
             '| Revision | Sampled minimum (mm) | Exposed sections | Peak exposure (mm²) |',
             '|---|---:|---:|---:|']
    for row in result['candidates']:
        wall = row['sampled_minimum_mm']
        observed = 'unknown' if wall is None else f'{wall:.3f}'
        lines.append(f"| {row['job']} | {observed} | {row['exposed_sections']} | {row['peak_exposed_mm2']:.3f} |")
    for candidate, reasons in result.get('ranking',{}).get('excluded',{}).items():
        lines.append('')
        lines.append(f"Excluded {candidate} — {', '.join(reasons)}.")
    if result.get('mechanics'):
        lines.extend(['','| Candidate | Critical tensile alignment | Mechanical conflicts |','|---|---|---|'])
        for label,entry in result['mechanics']['candidates'].items():
            shares = ', '.join(f"{k} {v['alignment']:.2f} {v['flag']}" for k,v in entry['features'].items())
            note = ' (needs supports, not exported)' if entry['needs_support'] else ''
            lines.append(f"| {label}{note} | {shares or 'unknown'} | {'; '.join(entry['conflicts']) or 'none flagged'} |")
        lines.extend(['',mechanics.LIMITS])
    if result.get('preferred'):
        lines.extend(['','First for review — '+', '.join(result['preferred'])])
    if result.get('comparison'):
        lines.extend(['','![Comparison](comparison.png)'])
    (summary/'report.md').write_text('\n'.join(lines+['',*LIMITS])+'\n')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--bracket',action='store_true')
    mode.add_argument('--source')
    parser.add_argument('--file',default='model.stl')
    parser.add_argument('--layer',type=float,default=.2)
    parser.add_argument('--minimum',type=float)
    for k in asdict(bracket.Constraints()):
        parser.add_argument('--'+k.replace('_','-'),type=float)
    args = vars(parser.parse_args())
    inputs = {k:args.pop(k) for k in asdict(bracket.Constraints())}
    inputs = {k:v for k,v in inputs.items() if v is not None}
    try:
        if args.pop('bracket'):
            args['limits'] = bracket.Constraints(**inputs)
        elif inputs:
            parser.error('Root limits apply only with --bracket')
        result = run(**args)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))
    return int(result['status'] not in ('compared','unchanged'))


if __name__ == '__main__':
    raise SystemExit(main())
