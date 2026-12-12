"""Build and independently check a new three-pocket tray with the SolidCraft CLI."""
import argparse
from dataclasses import asdict
import json
import re
import subprocess

import workflow
from . import cad, demo, quality
from .organizer import Brief, DividerBrief, EPS, measure, near
from .paths import ROOT

LIMITS = ['Geometry exercise only. No material, service load, slicing, finish or physical validation.',
          'Screen limited to this rectangular pattern. Physical tolerances remain untested.']


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def command(*args):
    return subprocess.run([demo.SOLIDCRAFT, *args], check=True, text=True,
                          capture_output=True, timeout=30).stdout


def trial(job, brief, center):
    # Vary a copy of the saved feature tree, then restore from that changed state.
    # Volume and envelope are invariant here, so also re-section both exports.
    source = job/'model.sc'
    changed = round(center + (0.5 if round(brief.available-center, 3) >= 2.5 else -0.5), 3)
    if changed < 1:
        raise ValueError('Insufficient space for the parameter trial')
    reports = {}
    for stem, value in [('trial', changed), ('restored', center)]:
        path = job/f'{stem}.sc'
        stl = job/f'{stem}.stl'
        snapshot = json.loads(command('run', source, '--param', f'middle={value} mm',
                                      '--save', path, '--out', stl))
        body, = cad.bodies(snapshot).values()
        if body['name'] != 'Tray' or body['faces'] != 21:
            raise ValueError('Trial changed body identity or topology')
        near(body['bbox']['min'], [0]*3, 'Trial origin')
        near(body['bbox']['max'], brief.expected(value)['size'], 'Trial envelope')
        if abs(body['volume_mm3']-brief.expected(value)['volumes'][-1]) > .001:
            raise ValueError('Trial changed material volume')
        report = measure(stl.read_bytes(), brief, value)
        reports[stem] = dict(body=body, mesh=report['mesh']['sha256'], widths=report['openings_mm'])
        source = path
    write(job/'trial.json', reports)


def build(job, brief, center):
    from .preview import geo
    expected = brief.expected(center)
    write(job/'model.json', brief.script(center))
    write(job/'model-expected.json', expected)
    version = command('--version').strip()
    demo.rebuild(demo.SOLIDCRAFT, job, 'model', expected)
    stages = json.loads((job/'model-stages.json').read_text())
    cuts = brief.cad_widths(stages, center)
    try:
        observation = measure((job/'model.stl').read_bytes(), brief, center)
        near(observation['openings_mm'], cuts, 'CAD and mesh widths')
        trial(job, brief, center)
    except geo.errors.GEOSException as exc:
        raise ValueError('Mesh section analysis failed') from exc
    observation.update(cad_cut_mm=cuts, solidcraft=version)
    write(job/'measurements.json', observation)
    return observation


def capture(job):
    for view in ('top', 'iso', 'front', 'right'):
        command('snapshot', job/'model.sc', '--view', view, '--width', '720', '--height', '480',
                '--no-grid', '--no-axes', '--body', 'Tray:color=#368782', '--out', job/f'{view}.png')


def initialize(job, brief, center):
    workflow.init(job)
    review = json.loads((job/'review.json').read_text())
    review.update(revision=job.name, geometry_record=None, limitations=LIMITS, fit_plan=dict(kind='standalone', interfaces=[]))
    write(job/'review.json', review)
    write(job/'requirements.json', asdict(brief))
    lines = ['# Three-pocket organizer', '', 'Standalone desktop geometry exercise without photo references.',
             'The intended bed face is Z = 0. Keep the top open and the front and touch rim clean.',
             'Prefer symmetric dividers. Only the middle span and its dependent side spans may vary.',
             *LIMITS, '', '| Feature | mm | Numerical check | Source | Confidence |',
             '|---|---|---|---|---|']
    for key, value in asdict(brief).items():
        lines.append(f'| {key} | {value} | {EPS} | fixed design input | nominal only |')
    lines.append(f'| Left, middle, right | {brief.layout(center)} | {EPS} | derived layout | predicted |')
    (job/'brief.md').write_text('\n'.join(lines)+'\n')


def checkpoint(name, brief):
    """Resume only a measured, failed opening check. Re-read the mesh before using it."""
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}',name):
        raise ValueError('Use a saved study name')
    parent = ROOT/'jobs'/name
    if parent.is_symlink() or parent.parent.is_symlink():
        raise ValueError('Use a local study')
    prior = json.loads((parent/'result.json').read_text())
    if (prior['job']!=name or prior['requirements']!=asdict(brief)
            or prior['status'] not in ('interrupted','tool_failure','building','budget')):
        raise ValueError('Expected interrupted study or exhausted budget with identical requirements')
    for index,item in reversed(list(enumerate(prior['attempts'],1))):
        if 'files' not in item:
            continue
        part = parent.with_name(f'{name}-r{index}')
        if part.is_symlink() or part.name!=item['job']:
            raise ValueError('Mismatched revision')
        if not {'model.stl','model.sc','requirements.json','measurements.json'} <= item['files'].keys():
            raise ValueError('Incomplete checkpoint')
        for key,digest in item['files'].items():
            path = part/key
            if path.parent!=part or path.is_symlink() or workflow.digest(path)!=digest:
                raise ValueError('Stale checkpoint')
        if json.loads((part/'requirements.json').read_text())!=asdict(brief):
            raise ValueError('Requirements changed')
        measured = measure((part/'model.stl').read_bytes(),brief,item['predicted'][1])
        near(measured['openings_mm'],item['observed'],'Checkpoint openings')
        if not any(brief.deficits(item['predicted'])):
            raise ValueError('No failed constraint to repair')
        return brief.correction(measured['openings_mm']),part.name
    raise ValueError('No measured revision to resume')


def run(name, brief, seed=28, attempts=2, resume=None):
    if not isinstance(name, str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,60}', name):
        raise ValueError('Use a simple new job name')
    if type(attempts) is not int or not 1 <= attempts <= 4:
        raise ValueError('Use one to four attempts')
    parent = None
    if resume:
        seed, parent = checkpoint(resume,brief)
    jobs = ROOT/'jobs'
    summary = jobs/name
    workflow.init(summary)
    write(summary/'requirements.json', asdict(brief))
    advice = quality.plan('Standalone desktop organizer with three pockets')
    write(summary/'quality.json', advice)
    result = dict(job=name, pattern='tray-v1', units='mm', requirements=asdict(brief),
                  budget=attempts, attempts=[], print_ready=False, limitations=LIMITS.copy())
    (summary/'brief.md').write_text('# Organizer study\n\nSee requirements.json for fixed inputs in mm. '
                                   'Only the divider positions can change.\n')

    def finish(status, reason):
        result.update(status=status, reason=reason)
        if status == 'geometry_verified' and len(result['attempts']) > 1:
            from .tray_view import comparison
            comparison(brief, result['attempts']).save(summary/'comparison.png')
            result['comparison'] = 'comparison.png'
        write(summary/'result.json', result)
        lines = ['# Organizer revision study', '', reason, '',
                 '| Revision | CAD widths (mm) | STL widths (mm) | Shortfall (mm) |',
                 '|---|---|---|---|']
        for item in result['attempts']:
            def display(key):
                return ' / '.join(f'{v:g}' for v in item[key]) if key in item else 'pending'
            lines.append(f"| {item['job']} | {display('cad')} | {display('observed')} | {display('deficits')} |")
        lines.extend(['', *[a['reason'] for a in result['attempts'] if 'reason' in a]])
        (summary/'report.md').write_text('\n'.join(lines+['', *result['limitations']])+'\n')
        return result

    if brief.largest_center < brief.center_min:
        gap = round(brief.center_min - brief.largest_center, 3)
        return finish('infeasible', f'Two outer walls, two dividers and all three minima require {brief.length+gap:g} mm. '
                      f'The fixed envelope is {brief.length:g} mm, short by {gap:g} mm. No dimensions changed.')
    center, seen, prior = seed, set(), None
    for index in range(attempts):
        try:
            layout = brief.layout(center)
        except ValueError as exc:
            return finish('invalid_layout', str(exc))
        if center in seen:
            return finish('repeated_state', 'Refusing to rebuild a previously tested layout.')
        seen.add(center)
        job = jobs/f'{name}-r{index+1}'
        try:
            initialize(job, brief, center)
        except FileExistsError:
            return finish('collision', 'Revision already exists. Choose a fresh study name.')
        item = dict(job=job.name, predicted=layout, parent=parent if not index else result['attempts'][-1]['job'],
                    requirements_sha256=workflow.digest(job/'requirements.json'))
        result['attempts'].append(item)
        finish('building', 'No conclusion until all measurements are available.')
        try:
            obs = build(job, brief, center)
        except KeyboardInterrupt:
            return finish('interrupted', 'Build interrupted. Retain the previous measurements and retry in a fresh study.')
        except (OSError, subprocess.SubprocessError, ImportError) as exc:
            return finish('tool_failure', f'{type(exc).__name__} during CAD or mesh analysis. '
                          'Check the SolidCraft CLI and preview environment. No substitution.')
        except (ValueError, KeyError, TypeError) as exc:
            return finish('verification_failed', str(exc))
        widths = obs['openings_mm']
        # Inputs are on a .001 mm grid. Dividing the remaining span by two
        # yields .0005 mm steps. Remove only verified float32 export noise.
        normalized = [round(v*2000)/2000 for v in widths]
        deficits = brief.deficits(normalized)
        try:
            near(widths, normalized, 'Measured width precision')
            near(deficits, brief.deficits(layout), 'Observed shortfalls')
        except ValueError as exc:
            return finish('verification_failed', str(exc))
        item.update(observed=widths, pockets_mm=obs['pockets_mm'], cad=obs['cad_cut_mm'], deficits=deficits,
                    mesh_sha256=obs['mesh']['sha256'], script_sha256=workflow.digest(job/'model.json'))
        report = quality.pocket_review(advice, obs, deficits)
        write(job/'quality.json', report)
        try:
            capture(job)
        except (OSError, subprocess.SubprocessError):
            result['limitations'].append(f'{job.name} CAD views incomplete.')
        item['files'] = {path.name: workflow.digest(path) for path in sorted(job.iterdir())
                         if not path.is_symlink() and path.is_file()
                         and path.name not in ('brief.md', 'review.json')}
        review = json.loads((job/'review.json').read_text())
        review['geometry_record'] = dict(pattern='tray-v1', revision=job.name, files=item['files'])
        write(job/'review.json', review)
        loss = sum(deficits)
        if report['status'] == 'nominal_openings_met':
            result['selected'] = job.name
            return finish('geometry_verified', 'CAD cuts and mesh openings agree and satisfy all nominal minima.')
        if prior is not None and loss >= prior:
            return finish('no_improvement', 'Total opening shortfall did not decrease.')
        prior = loss
        center = brief.correction(widths)
        item['next_center_mm'] = center
        item['reason'] = (f'Move each divider {abs(center-normalized[1])/2:g} mm '
                          f'{"outward" if center > normalized[1] else "inward"} to meet the limiting opening.')
    return finish('budget', 'Attempt limit reached with unresolved opening requirements.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    for key, default in asdict(Brief()).items():
        parser.add_argument('--'+key.replace('_','-'), type=float, default=default)
    parser.add_argument('--divider',type=float,help='Independent internal thickness in mm')
    parser.add_argument('--resume')
    parser.add_argument('--seed', type=float, default=28)
    parser.add_argument('--attempts', type=int, default=2)
    args = vars(parser.parse_args())
    try:
        name, seed, attempts = args.pop('name'), args.pop('seed'), args.pop('attempts')
        resume = args.pop('resume')
        divider = args.pop('divider')
        brief = Brief(**args) if divider is None else DividerBrief(**args,divider=divider)
        result = run(name, brief, seed, attempts, resume)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(result['status'] != 'geometry_verified')


if __name__ == '__main__':
    raise SystemExit(main())
