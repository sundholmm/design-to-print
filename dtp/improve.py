"""Compare rigid build orientations of a separate copy. No edits to source jobs or printer settings."""
import argparse
import json
import re
import subprocess

from shapely.errors import GEOSException

import workflow
from . import mechanics, mesh, screen
from .paths import ROOT, write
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
        from .pose_view import orientation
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


def run(name, *, source, file='model.stl', layer=.2, minimum=None):
    if not .01 <= layer <= 2:
        raise ValueError('Use a section interval from 0.01 to 2 mm')
    screen.source_path(source,file)
    if len(name)>61:
        raise ValueError('Study name too long')
    summary = fresh(name)
    result = dict(job=name,status='building',candidates=[],interval_mm=layer,
                  print_ready=False,limitations=LIMITS)
    write(summary/'result.json',result)
    try:
        reorient(summary,result,source,file,layer,minimum)
        mechanical(result,source,file)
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
    parser.add_argument('--source',required=True)
    parser.add_argument('--file',default='model.stl')
    parser.add_argument('--layer',type=float,default=.2)
    parser.add_argument('--minimum',type=float)
    try:
        result = run(**vars(parser.parse_args()))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))
    return int(result['status'] not in ('compared','unchanged'))


if __name__ == '__main__':
    raise SystemExit(main())
