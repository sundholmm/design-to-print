"""Local evidence bookkeeping. No network, CAD or printer actions."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
CHECKS = 'dimensions reference fit mesh manufacturing settings slicer toolpaths'.split()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def init(job):
    profile = ROOT / 'local/profile.json'
    profile.parent.mkdir(exist_ok=True)
    if not profile.exists():
        shutil.copyfile(ROOT / 'profile.example.json', profile)
    job.mkdir(parents=True, exist_ok=False)
    (job / 'brief.md').write_text('# Design brief\n\n| Feature | mm | Tolerance | Source | Confidence |\n|---|---|---|---|---|\n')
    review = dict(revision='', plate='', sliced_file='', sha256='', limitations=[],
                  checks={k: dict(status='pending', evidence='') for k in CHECKS})
    (job / 'review.json').write_text(json.dumps(review, indent=2) + '\n')


def check(job):
    data = json.loads((job / 'review.json').read_text())

    def artifact(name):
        path = (job / name).resolve()
        return path if path.is_relative_to(job.resolve()) and path.is_file() and path.stat().st_size else None

    errors = [k for k in ('revision', 'plate') if not str(data.get(k) or '').strip()]
    for key in CHECKS:
        item = data.get('checks', {}).get(key, {})
        if item.get('status') != 'pass' or not artifact(item.get('evidence', '')):
            errors.append(key)
    path = artifact(data.get('sliced_file', ''))
    if not path or path.suffix.lower() not in ('.3mf', '.gcode') or digest(path) != data.get('sha256'):
        errors.append('missing or changed slice')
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
            print('Evidence recorded and slice hash matches. Physical validation and dispatch approval remain separate.')
