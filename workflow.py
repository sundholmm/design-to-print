"""Local evidence bookkeeping. No network, CAD or printer actions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from dtp.local import setup
from dtp.fit import problems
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

| Feature | mm | Tolerance | Source | Confidence |
|---|---|---|---|---|
""")
    review = dict(schema=2, fit_plan=dict(kind='pending', interfaces=[]),
                  revision='', plate='', sliced_file='', sha256='', limitations=[],
                  checks={k: dict(status='pending', evidence='') for k in CHECKS})
    (job / 'review.json').write_text(json.dumps(review, indent=2) + '\n')


def check(job):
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

    errors = [k for k in ('revision', 'plate') if not str(data.get(k) or '').strip()]
    if 'schema' in data or 'fit_plan' in data:
        if data.get('schema') != 2:
            errors.append('unsupported review schema')
        errors.extend(problems(data.get('fit_plan'), artifact))
    if 'screen_report' in data:
        name = data['screen_report']
        path = artifact(name)
        try:
            if not path or path.name != 'screen.json':
                raise ValueError
            report = json.loads(path.read_text())
            if report['method'] != 'screen-v1' or report['job'] != job.name:
                raise ValueError
            source = artifact(report['file'])
            if not source or digest(source) != report['sha256']:
                raise ValueError
            for key in ('screen.png','samples.npz','roots.json'):
                evidence = artifact(str(Path(name).parent/key))
                if not evidence or digest(evidence) != report['artifacts'][key]:
                    raise ValueError
        except (ValueError, KeyError, TypeError, OSError):
            errors.append('missing, mismatched or changed geometry screen')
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['init', 'hash', 'check'])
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
            missing = check(job)
            if missing:
                raise SystemExit('Incomplete: ' + ', '.join(missing))
            if 'schema' not in json.loads((job / 'review.json').read_text()):
                print('Legacy review lacks interface checks. Reassess fit before proposing a full part.')
            print('Evidence recorded and slice hash matches. Physical validation and dispatch approval remain separate.')
