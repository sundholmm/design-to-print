"""Local evidence bookkeeping. No network, CAD or printer actions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from dtp.local import setup
from dtp.fit import problems, snap_problems
from dtp import mechanics
from dtp.slice import plate_payload

from dtp.paths import ROOT
CHECKS = 'dimensions reference fit mesh manufacturing settings slicer toolpaths'.split()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def init(job):
    setup(ROOT)
    job.mkdir(parents=True, exist_ok=False)
    (job / 'brief.md').write_text("""# Design brief

Purpose, loads, environment, material and references

Viewing direction, visible faces, touch surfaces and protected features

Required outcomes, ordered preferences, alternatives, decision and trial needed

Classify each source as measured, derived or estimated.
For snap interfaces record root and hook sections, travel and bending direction per docs/reference.md.

## Function, loads and print orientation

Classify the part as functional or decorative in review.json before CAD. Unknown function stays pending.
Record intended function, contact and restraint, permitted motion, assembly order and service environment.

| Feature | Load case | Applied at | Restrained at | Direction (part axes) | Magnitude or travel | Source | Confidence | Consequence |
|---|---|---|---|---|---|---|---|---|

Likely fracture location, local tensile axis and the layer interface that could open or shear, per feature.
Sketch the force path with arrows, layer planes, root and possible crack.
Compare the current pose, a tilt near 45° and a side pose near 90° from a named datum per docs/mechanics.md.
Provisional pose and reasons, or exploratory status and the experiment needed.

| Feature | mm | Tolerance | Source | Confidence |
|---|---|---|---|---|
""")
    review = dict(schema=3, fit_plan=dict(kind='pending', interfaces=[]),
                  mechanics=dict(version=mechanics.VERSION, classification='pending'),
                  revision='', plate='', sliced_file='', sha256='', limitations=[],
                  checks={k: dict(status='pending', evidence='') for k in CHECKS})
    (job / 'review.json').write_text(json.dumps(review, indent=2) + '\n')


def design_review(job, data, artifact):
    from dtp import quality, underside
    errors = []
    remaining = {p.name for p in job.iterdir() if p.suffix.lower() == '.stl'}
    names = data.get('screen_reports', [])
    if not isinstance(names, list):
        return ['invalid screen list']
    if 'screen_report' in data:
        names = [data['screen_report'], *names]
    for name in names:
        try:
            path = artifact(name)
            if not path or path.name != 'screen.json':
                raise ValueError
            report = json.loads(path.read_text())
            if report['method'] != 'screen-v1' or report['job'] != job.name:
                raise ValueError
            source = artifact(report['file'])
            if not source or digest(source) != report['sha256']:
                raise ValueError
            folder = Path(name).parent
            for key in ('screen.png','samples.npz','roots.json'):
                evidence = artifact(str(folder/key))
                if not evidence or digest(evidence) != report['artifacts'][key]:
                    raise ValueError
            remaining.discard(report['file'])
            if 'ledges' not in report:
                errors.append('repeat geometry screen for design review')
                continue
            if (source.stat().st_size > 84+50*200000
                    or report['ledges'] != underside.planes(source.read_bytes(),report['topology'])
                    or report['proposals'] != quality.corrections(report)):
                raise ValueError
            if 'comparison' in report:
                prior = artifact(str(folder/'before.stl'))
                if (not prior or digest(prior) != report['comparison']['before_sha256']
                        or report['comparison']['after_sha256'] != report['sha256']):
                    raise ValueError
            record = artifact(str(folder/'decisions.json'))
            if not record:
                errors.append('missing design review')
            else:
                errors.extend(underside.unresolved(report,digest(path),json.loads(record.read_text()),artifact))
        except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError):
            errors.append('missing, mismatched or changed geometry screen')
    screened = set()
    if remaining:
        for report_path in job.glob('screen-*/screen.json'):
            path = artifact(str(report_path.relative_to(job)))
            if path:
                try:
                    screened.add(json.loads(path.read_text())['file'])
                except (ValueError,TypeError,KeyError,OSError):
                    errors.append('unreadable geometry screen')
    for file in sorted(remaining):
        manual = data.get('manual_screens', {})
        item = manual.get(file) if isinstance(manual,dict) else None
        source = artifact(file)
        if not (isinstance(item,dict) and source and digest(source)==item.get('sha256')
                and isinstance(item.get('reason'),str) and item['reason'].strip()
                and artifact(item.get('evidence')) and item.get('status')=='reviewed'
                and file not in screened):
            errors.append('missing geometry screen for '+file)
    return errors


def check(job, design_only=False, stage=None, notices=None):
    """Stage is preflight, design or check. Notices collect displayed unknowns without passing them."""
    stage = stage or ('design' if design_only else 'check')
    if job.is_symlink() or job.parent.is_symlink():
        return ['invalid job directory']
    try:
        data = json.loads((job / 'review.json').read_text())
    except (ValueError, OSError):
        return ['missing or invalid review.json']
    if not isinstance(data, dict) or not isinstance(data.get('checks'), dict):
        return ['invalid review structure']

    def artifact(name):
        if not isinstance(name, str) or not name.strip() or Path(name).is_absolute() or '..' in Path(name).parts:
            return None
        try:
            path = (job / name).resolve(strict=True)
        except (ValueError, OSError, RuntimeError):
            return None
        return path if path.is_relative_to(job.resolve()) and path.is_file() and path.stat().st_size else None

    # One shared force and orientation review for every stage and entry point.
    above = job.resolve().parents
    found, notes, _ = mechanics.review(data, artifact, stage, above[1] if len(above) > 1 else None, job.name)
    if notices is not None:
        notices.extend(notes)
    if stage == 'preflight':
        return found
    if stage == 'design':
        if not any(p.suffix.lower()=='.stl' for p in job.iterdir()):
            return ['missing job STL']
        return design_review(job,data,artifact) + snap_problems(data.get('fit_plan'), artifact) + found
    errors = [k for k in ('revision', 'plate') if not str(data.get(k) or '').strip()]
    if 'schema' in data or 'fit_plan' in data:
        if data.get('schema') not in (2, 3):
            errors.append('unsupported review schema')
        errors.extend(problems(data.get('fit_plan'), artifact))
    errors.extend(found)
    errors.extend(design_review(job, data, artifact))
    if 'correction_record' in data:
        record = data['correction_record']
        try:
            files = record['files']
            if (record['revision'] != job.name or data['revision'] != job.name
                    or not isinstance(files, dict) or not {'model.stl','sections.json'} <= set(files)):
                raise ValueError
            for name, signature in files.items():
                target = artifact(name)
                if not target or digest(target) != signature:
                    raise ValueError
        except (ValueError, KeyError, TypeError, OSError):
            errors.append('missing, mismatched or changed correction evidence')
    if 'design_record' in data:
        try:
            record = data['design_record']
            files = record['files']
            if (record['revision']!=job.name or data['revision']!=job.name
                    or not {'model.sc','model.json','model.stl','model.step','mesh.json',
                            'measurements.json','requirements.json','trial.stl','restored.stl',
                            'top.png','front.png','right.png','iso.png'} <= set(files)):
                raise ValueError
            for name, signature in files.items():
                target = artifact(name)
                if not target or digest(target)!=signature:
                    raise ValueError
        except (ValueError,TypeError,KeyError,OSError,AttributeError):
            errors.append('missing, mismatched or changed design evidence')
    if 'divider_report' in data:
        try:
            path = artifact('dividers.json')
            if not path or digest(path)!=data['divider_report'] or 'layer_report' not in data:
                raise ValueError
            report = json.loads(path.read_text())
            if (report['method']!='tray-paths-v1' or report['revision']!=job.name
                    or report['plate']!=1 or str(data['plate'])!='1' or report['sha256']!=data['sha256']
                    or report['mesh_sha256']!=digest(artifact('model.stl'))
                    or report['project_sha256']!=digest(artifact(job.name+'.3mf'))):
                raise ValueError
            if 'studio_result_sha256' in report:
                result = artifact('result.json')
                if (digest(result) if result else None) != report['studio_result_sha256']:
                    raise ValueError
            if report['missing']:
                errors.append('unresolved divider paths')
        except (ValueError,TypeError,KeyError,OSError,AttributeError):
            errors.append('missing, mismatched or changed divider evidence')
    if 'mixed_report' in data:
        try:
            path = artifact('plate.json')
            if not path or digest(path)!=data['mixed_report']:
                raise ValueError
            plate = json.loads(path.read_text())
            if (plate['job']!=job.name or data['revision']!=job.name or str(data['plate'])!='1'
                    or data['sliced_file']!=job.name+'.gcode.3mf' or plate['sha256']!=data['sha256']
                    or plate['files'][job.name+'.3mf']!=plate['project_sha256']):
                raise ValueError
            for key,signature in plate['files'].items():
                target = artifact(key)
                if not target or digest(target)!=signature:
                    raise ValueError
        except (ValueError,TypeError,KeyError,OSError,AttributeError):
            errors.append('missing, mismatched or changed mixed plate evidence')
    if 'layer_report' in data:
        try:
            record = data['layer_report']
            path = artifact(record['file'])
            if not path or path.name!='layers.json' or digest(path)!=record['sha256']:
                raise ValueError
            report = json.loads(path.read_text())
            files = report['files']
            if (report['method']!='layers-v1' or report['job']!=job.name or data['revision']!=job.name
                    or str(report['plate'])!=str(data['plate']) or data['sliced_file']!=job.name+'.gcode.3mf'
                    or files[data['sliced_file']]!=data['sha256'] or 'model.stl' not in files
                    or job.name+'.3mf' not in files or 'layer-1.png' not in report['artifacts']):
                raise ValueError
            for folder, entries in [(Path('.'),files),(Path(record['file']).parent,report['artifacts'])]:
                for key,signature in entries.items():
                    target = artifact(str(folder/key))
                    if not target or digest(target)!=signature:
                        raise ValueError
            if report['pending']:
                errors.append('unresolved layer review')
        except (ValueError,TypeError,KeyError,OSError,AttributeError):
            errors.append('missing, mismatched or changed layer evidence')
    if 'geometry_record' in data:
        from dtp.organizer import record_errors
        errors.extend(record_errors(data['geometry_record'], data.get('revision'), job.name, artifact, digest))
    for key in CHECKS:
        item = data.get('checks', {}).get(key, {})
        if not isinstance(item, dict) or item.get('status') != 'pass' or not artifact(item.get('evidence', '')):
            errors.append(key)
    path = artifact(data.get('sliced_file', ''))
    if not path or path.suffix.lower() not in ('.3mf', '.gcode') or digest(path) != data.get('sha256'):
        errors.append('missing or changed slice')
    elif path.suffix.lower() == '.3mf' and not plate_payload(path, data.get('plate')):
        errors.append('missing or invalid selected plate G-code')
    return errors


MESSAGES = dict(
    preflight='Force and orientation record is consistent so far. CAD, slicing, physical trials and approval remain separate.',
    design='Design findings recorded. Sliced paths, physical trials and approval remain separate.',
    check='Evidence recorded and slice hash matches. Physical validation and dispatch approval remain separate.')


def report(job, stage='check'):
    """One result for the CLI and the client bridge. Never grants print permission."""
    if stage not in MESSAGES:
        raise ValueError('Use preflight, design or check')
    notices = []
    errors = check(job, stage=stage, notices=notices)
    kind = None
    try:
        kind = json.loads((job / 'review.json').read_text())['fit_plan']['kind']
    except (ValueError, OSError, KeyError, TypeError):
        pass
    return dict(job=job.name, stage=stage, complete=not errors, errors=errors, notices=notices,
                scope='coupon trial only' if kind == 'coupon' else 'full part',
                message=MESSAGES[stage] if not errors else 'Incomplete. Resolve each item or keep the job on hold.',
                print_ready=False, authorization=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['init', 'hash', 'preflight', 'design', 'check'])
    parser.add_argument('target')
    args = parser.parse_args()
    if args.action == 'hash':
        print(digest(Path(args.target)))
    else:
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', args.target):
            parser.error('Use a simple job name')
        job = ROOT / 'jobs' / args.target
        if args.action == 'init':
            init(job)
            print(job)
        else:
            result = report(job, args.action)
            for note in result['notices']:
                print('Note: ' + note)
            if result['errors']:
                raise SystemExit('Incomplete: ' + ', '.join(result['errors']))
            if args.action == 'check' and 'schema' not in json.loads((job / 'review.json').read_text()):
                print('Legacy review lacks interface checks. Reassess fit before proposing a full part.')
            if result['scope'] == 'coupon trial only' and args.action == 'check':
                print('Coupon trial only. A full part still needs matching physical evidence.')
            print(result['message'])
