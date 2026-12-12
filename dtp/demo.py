"""Reproduce the sample jobs from packaged exports or headless SolidCraft."""
import json
import shutil
import subprocess

import workflow
from .mesh import inspect

SOLIDCRAFT = "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli"

NAMES = ('organizer', 'coupon', 'bracket', 'detail')


def rebuild(cli, folder, stem, expected):
    commands = json.loads((folder / f'{stem}.json').read_text())['commands']
    stages = []
    for i, step in enumerate(commands):
        if not step['command'].startswith('solid.'):
            continue
        result = subprocess.run(
            [cli, 'run', '-', '--param-check', 'strict'], check=True, timeout=90,
            input=json.dumps({'commands': commands[:i+1]}), text=True, capture_output=True)
        measured = json.loads(result.stdout)
        body, = measured['bodies']
        stages.append(body)
        (folder / f'{stem}-stages.json').write_text(json.dumps(stages, indent=2) + '\n')
        if len(stages) > len(expected['volumes']) or not body['closed'] or abs(body['volume_mm3'] - expected['volumes'][len(stages)-1]) > .001:
            raise ValueError(f'{stem} stage {len(stages)} failed CAD volume or closure check')
    if len(stages) != len(expected['volumes']):
        raise ValueError('Unexpected number of solid operations')
    subprocess.run([cli, 'run', folder / f'{stem}.json', '--quiet', '--quality', 'fine',
                    '--save', folder / f'{stem}.sc', '--out', folder / f'{stem}.step',
                    '--out', folder / f'{stem}.stl'], timeout=90, check=True, capture_output=True)


def run(root, name, cli=None):
    if name not in NAMES:
        raise ValueError('Unknown demo')
    source = root / 'examples' / name
    for number in range(1, 10001):
        job = root / 'jobs' / f'demo-{name}-{number:03}'
        try:
            workflow.init(job)
            break
        except FileExistsError:
            continue
    else:
        raise ValueError('No free demo revision')
    for path in source.iterdir():
        if path.name == 'brief.md' or path.suffix in ('.png', '.json') or (path.suffix == '.stl' and not cli):
            shutil.copyfile(path, job / path.name)
    review = json.loads((job / 'review.json').read_text())
    review['revision'] = job.name
    review['limitations'] = ['Demo only. Slicing, physical fit and human review remain pending.']
    plan = review['fit_plan']
    plan['kind'] = {'organizer': 'standalone', 'coupon': 'coupon', 'bracket': 'assembly', 'detail': 'standalone'}[name]
    if name in ('coupon','bracket'):
        plan['interfaces'].append(dict(name='pin' if name == 'coupon' else 'mount',
                                       scale=1, spec='brief.md', dimensions='pending'))
    (job / 'review.json').write_text(json.dumps(review, indent=2) + '\n')
    results = {}
    for stem in (('model', 'pin') if name == 'coupon' else ('model',)):
        expected = json.loads((job / f'{stem}-expected.json').read_text())
        if cli:
            rebuild(cli, job, stem, expected)
        volume = expected['volumes'][-1]
        result = inspect((job / f'{stem}.stl').read_bytes(), expected['size'], .02,
                         volume, volume * .001)
        results[stem] = result
    (job / 'mesh.json').write_text(json.dumps(results, indent=2) + '\n')
    lines = [f'# {name.title()} demo', '', 'Source — ' + ('SolidCraft rebuild' if cli else 'bundled STL'),
             '', '| Part | Extents (mm) | Signed volume (mm³) | Shells | Mesh screen |',
             '|---|---|---|---|---|']
    for stem, r in results.items():
        size = ' × '.join(f'{v:.3f}' for v in r['size_mm'])
        verdict = ', '.join(r['errors']) or 'pass'
        lines.append(f"| {stem} | {size} | {r['signed_mm3']:.3f} | {r['shells']} | {verdict} |")
    lines += ['', 'See mesh.json for hashes, thresholds and unchecked properties.',
              'CAD references are in brief.md. No slice, physical verification or print approval.']
    (job / 'report.md').write_text('\n'.join(lines) + '\n')
    return {'job': job.name, 'mode': 'SolidCraft' if cli else 'offline',
            'mesh_pass': not any(r['errors'] for r in results.values()),
            'report': f'jobs/{job.name}/report.md', 'print_ready': False}
