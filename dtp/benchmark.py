"""Repeatable offline intake, CAD revision and optional Studio regression cases."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

import workflow
from . import design, redesign
from .paths import ROOT


def cases():
    for i in range(10):
        bounds = ('12 × 8 × 4.2 cm', '120 mm by 8 cm by 42 mm',
                  '120x80x42 mm', '120 by 80 mm, 42 mm tall')[i % 4]
        purpose = ('pens', 'bits', 'buttons', 'coins', 'washers')[i % 5]
        tray = f'Three-pocket tray for {purpose}, {bounds}, middle {40+i} mm, side {30+i%2} mm'
        cup = f'{"square" if i%2 else "round"} pen cup {40+i} mm across, {50+i} mm high'
        yield tray, 'planned'
        yield cup, 'planned'
        yield tray + ', 6 mm walls', 'infeasible'
        yield cup + f', opening {40+i} mm', 'infeasible'
        yield tray + (', with removable dividers', ', mounting holes', ', 55 mm tall',
                      ', sliding lid', ', clips onto a shelf')[i % 5], 'needs_input'
        yield ('Faceplate for a dial', 'Snap-fit enclosure', 'Adapter for a rail',
               'Cable clip', 'Bracket for a shelf', 'Sliding cover', 'Organizer',
               'Pen holder', 'Tray with a hinge', 'Pencil pot')[i] + f', {20+i} mm wide', 'needs_input'


def slice_tray(job, template):
    from . import repair, studio, layers, dividers
    source = layers.source_path(template,'model.stl')
    project = source.with_name(template+'.3mf')
    if project.is_symlink():
        raise ValueError('Use a regular Studio project')
    files,settings,digest = studio.archive(project,False)
    profile,installed = repair.check_profile(settings)
    _,_,_,data,observed = repair.verified(job)
    if tuple(observed['mesh']['size_mm']) != (120,80,42):
        raise ValueError('Expected benchmark envelope')
    from .mesh import checked
    mesh = checked(source.read_bytes())
    if mesh['errors'] or tuple(mesh['min_mm']) != (0,0,0) or tuple(mesh['max_mm']) != (120,80,42):
        raise ValueError('Use a checked 120 × 80 × 42 mm origin-based tray template')
    replacement = studio.remesh(files,source.read_bytes(),data)
    origin = studio.geometry(replacement,data)
    redesign.write(job/'installed.json',installed)
    studio.slice_project(job,replacement,settings)
    try:
        result = repair.assess(job,profile,settings,origin,observed,None)
    except dividers.FootprintError:
        job,result = repair.retry_bottom(job,profile,settings,origin,observed)
    return dict(template_sha256=digest,job=job.name, **result)


def run(name=None, template=None, phrasing=False):
    if phrasing and (name or template):
        raise ValueError('The phrasing suite is planning only')
    if template and not name:
        raise ValueError('Supply --build NAME for local Studio runs')
    if template:
        from . import studio
        studio.require_graphics()
    if name:
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,32}',name):
            raise ValueError('Use a fresh short job name')
        summary = ROOT/'jobs'/name
        workflow.init(summary)
    rows = []
    briefs = json.loads(Path(__file__).with_name('briefs.json').read_bytes()) if phrasing else cases()
    for i,(idea,expected) in enumerate(briefs,1):
        plan = design.strategy(design.intake(idea))
        row = dict(id=i,idea=idea,expected=expected,actual=plan['status'],ok=plan['status']==expected)
        rows.append(row)
        if name and row['ok'] and expected=='planned':
            result = design.run(f'{name}-{i}',idea,build=True)
            row.update(build=result['status'],ok=result['status']=='geometry_verified',
                       revision=result.get('revision'),reason=result.get('reason'))
            if row['ok'] and template and plan['selected']['pattern']=='tray-v1':
                try:
                    row['slice'] = slice_tray(summary.with_name(result['revision']),template)
                    row['ok'] = not row['slice']['missing']
                except (OSError,subprocess.SubprocessError) as exc:
                    row.update(ok=False,slice_error=str(exc))
                    redesign.write(summary/'cases.json',rows)
                    raise
                except (ValueError,KeyError) as exc:
                    row.update(ok=False,slice_error=str(exc))
        if name:
            redesign.write(summary/'cases.json',rows)
    counts = dict(total=len(rows),passed=sum(r['ok'] for r in rows),
                  outcomes=dict(Counter(r['actual'] for r in rows)),
                  verified=sum(r.get('build')=='geometry_verified' for r in rows),
                  sliced=sum('slice' in r for r in rows),print_ready=False)
    if name:
        redesign.write(summary/'summary.json',counts)
    return counts,[r for r in rows if not r['ok']]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phrasing',action='store_true')
    parser.add_argument('--build')
    parser.add_argument('--tray-template')
    args = parser.parse_args()
    counts,errors = run(args.build,args.tray_template,args.phrasing)
    print(json.dumps(dict(counts=counts,failures=errors),indent=2))
    raise SystemExit(bool(errors))
