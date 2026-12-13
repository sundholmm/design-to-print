"""Recompute a private organizer comparison from existing Studio jobs only."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import re

import workflow
from . import dividers, mixed, profiles, repair, studio
from .paths import ROOT
from .redesign import write


def tray(job):
    if job.is_symlink() or job.parent.is_symlink() or any(p.is_symlink() for p in job.iterdir()):
        raise ValueError('Use regular local job files')
    review,brief,center,data,obs = repair.verified(job)
    name = job.name
    gaps = workflow.check(job)
    if any('changed' in issue or 'invalid' in issue for issue in gaps):
        raise ValueError('Changed or incomplete evidence in '+name)
    saved = repair.read(job/'dividers.json')
    project,settings,project_hash = studio.archive(job/(name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(name+'.gcode.3mf'),True)
    origin = studio.geometry(project,data)
    if (review['sliced_file']!=name+'.gcode.3mf' or saved['revision']!=name or saved['plate']!=1
            or workflow.digest(job/'dividers.json')!=review['divider_report'] or
            review['sha256']!=digest or saved['sha256']!=digest or saved['project_sha256']!=project_hash
            or settings!=actual or studio.geometry(sliced,data)!=origin):
        raise ValueError('Changed geometry or slice in '+name)
    code = sliced[studio.PLATE]
    version, = re.findall(r'^; BambuStudio (\S+)',code.decode(),re.M)
    current = dividers.inspect(code.decode(),origin,obs,settings)
    # JSON stores interval tuples as arrays.
    current['intervals_mm'] = [list(pair) for pair in current['intervals_mm']]
    for key in ('missing','observations','intervals_mm'):
        if current[key]!=saved[key]:
            raise ValueError('Replayed '+key+' differs in '+name)
    result_hash,notes = repair.studio_result(job)
    locked = dict(asdict(brief),center=center)
    locked.pop('divider',None)
    heights = {r['layer']:r['z_mm'] for r in current['observations']}
    missing = [dict(layer=i,divider=d,z_mm=heights[i]) for i,d in current['missing']]
    details = dict(job=name,studio=version,locked_mm=locked,origin_mm=origin,bed_face='Z=0',
                   profile=profiles.effective(settings),machine=profiles.machine_evidence(settings),
                   bed_polygon=settings['printable_area'],settings_sha256=sha256(
                       json.dumps(settings,sort_keys=True).encode()).hexdigest(),
                   files={k:workflow.digest(job/k) for k in ('model.stl','dividers.json','review.json',
                          name+'.3mf',name+'.gcode.3mf')},studio_result_sha256=result_hash,
                   gcode_sha256=sha256(code).hexdigest(),divider_mm=brief.partition,
                   openings_mm=obs['openings_mm'],pocket_layers=len(heights),missing=missing,
                   warnings=notes+saved['warnings'],pending=gaps)
    return details


def run(name, sources, plate=None):
    if name in sources or not sources or len(set(sources))!=len(sources) or any(
            not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,64}',v) for v in [name,*sources]):
        raise ValueError('Use distinct local source jobs and a new report name')
    rows = [tray(ROOT/'jobs'/key) for key in sources]
    for row in rows[1:]:
        for key in ('locked_mm','origin_mm','studio','settings_sha256','pocket_layers'):
            if row[key]!=rows[0][key]:
                raise ValueError('Unmatched comparison field '+key)
    combined = mixed.replay(plate) if plate else None
    job = ROOT/'jobs'/name
    workflow.init(job)
    report = dict(trays=rows,combined=combined,print_ready=False,
                  physical='Pending measurements, photographs, retention, wear, time and mass.')
    write(job/'comparison.json',report)
    lines = ['# Organizer path study','', 'Saved Studio paths. Physical checks remain pending.','',
             '| Revision | Divider mm | Openings mm | Missing layers / pocket layers | Missing pairs |',
             '|---|---:|---|---:|---:|']
    for row in rows:
        count = len({v['layer'] for v in row['missing']})
        widths = ' / '.join(f'{v:.3f}' for v in row['openings_mm'])
        lines.append(f"| {row['job']} | {row['divider_mm']} | {widths} | {count} / {row['pocket_layers']} | {len(row['missing'])} |")
    for row in rows:
        missing = sorted({(m['layer'],m['z_mm']) for m in row['missing']})
        lines.extend(['',f"## {row['job']}",''])
        if 0<len(missing)<=12:
            lines.append('Missing at '+', '.join(f'layer {i} ({z:g} mm)' for i,z in missing)+'.')
        lines.extend('- '+note for note in row['warnings']+row['pending'])
    if combined:
        lines.extend(['','## Separate mixed plate','',f"Replayed {len(combined['objects'])} objects.",
                      *('- '+note for note in combined['pending'])])
    lines.extend(['',report['physical'],'See comparison.json for hashes, placement and every missing pair.'])
    (job/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    return job/'report.md'


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('sources',nargs='+')
    parser.add_argument('--plate')
    args = parser.parse_args()
    print(run(args.name,args.sources,args.plate))
