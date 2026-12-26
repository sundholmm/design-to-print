"""What each print taught, good or bad. Results inform later parts and never pass or fail a review."""
import argparse
import calendar
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
import zipfile

from .mechanics import KINDS, alignment, family, pose_matrix

# Loaded features share their types with the mechanics record. The rest cover what any print can teach.
TYPES = (*KINDS, 'fit', 'seal', 'surface', 'whole')
OBSERVED = ('worked', 'partial', 'failed')
RESULTS = ('sent', *OBSERVED, 'not_printed', 'skipped')
RECENT_DAYS = 14
SHOWN = 5
FIELDS = ('kind', 'result', 'alignment', 'sizes', 'material', 'process', 'facts', 'slice_sha256', 'source')


def rows(root, entry=None):
    folder = root/'local'
    db = folder/'calibration.sqlite3'
    if folder.is_symlink() or db.is_symlink():
        raise ValueError('Private directory must be local')
    if entry is None and not db.exists():
        return []
    folder.mkdir(mode=0o700, exist_ok=True)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS outcomes (
            id INTEGER PRIMARY KEY, recorded TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT NOT NULL, result TEXT NOT NULL,
            alignment REAL, sizes TEXT NOT NULL, material TEXT, process TEXT, facts TEXT NOT NULL,
            slice_sha256 TEXT, source TEXT NOT NULL)""")
        conn.row_factory = sqlite3.Row
        if entry is not None:
            values = [json.dumps(entry[k], sort_keys=True) if k in ('sizes', 'facts') else entry[k] for k in FIELDS]
            # Saving the same result twice is harmless. The same slice may be printed again.
            if entry['result'] == 'sent' or not conn.execute('SELECT 1 FROM outcomes WHERE '+' AND '.join(k+' IS ?' for k in FIELDS), values).fetchone():
                conn.execute('INSERT INTO outcomes(%s) VALUES(%s)' % (','.join(FIELDS), ','.join('?'*len(FIELDS))), values)
        found = [dict(r) for r in conn.execute('SELECT * FROM outcomes ORDER BY id')]
    for row in found:
        row.update({k: json.loads(row[k]) for k in ('sizes', 'facts')})
    return found


def folder(root, name):
    job = root/'jobs'/name if isinstance(name, str) and re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', name) else None
    if job is None or job.is_symlink() or job.parent.is_symlink() or not (job/'review.json').is_file():
        raise ValueError('Expected an existing job name')
    return job


def presets(path):
    """Material and process named in a sliced archive. Several different filaments stay unknown."""
    try:
        with zipfile.ZipFile(path) as z:
            data = json.loads(z.read('Metadata/project_settings.config'))
        names = data.get('filament_settings_id')
        names = {names} if isinstance(names, str) else set(names or [])
        process = data.get('print_settings_id')
        return (names.pop() if len(names) == 1 else None), process if isinstance(process, str) else None
    except (OSError, KeyError, ValueError, TypeError, AttributeError, zipfile.BadZipFile):
        return None, None


def save(root, name, result, kind='whole', facts=(), sizes=None, slice_file=None, feature=None, material=None, process=None):
    """Store one result. Conditions left out are read from the job, and unknown ones stay empty."""
    job = folder(root, name)
    data = json.loads((job/'review.json').read_text())
    record = data.get('mechanics') if isinstance(data.get('mechanics'), dict) else {}
    facts, sizes = [f.strip() for f in facts], dict(sizes or {})
    if kind not in TYPES or result not in RESULTS or not all(facts) or (result in OBSERVED and not facts):
        raise ValueError('Give a feature type, a result and what was observed')
    if any(not str(k).strip() or type(v) not in (int, float) or not math.isfinite(v) for k, v in sizes.items()):
        raise ValueError('Sizes are named numbers in mm')
    share = None
    if feature is not None:
        item = next((f for f in record.get('features') or [] if isinstance(f, dict) and f.get('id') == feature), None)
        if not item:
            raise ValueError('Name a feature in the mechanics record or leave it out')
        kind = item.get('kind') if kind == 'whole' and item.get('kind') in KINDS else kind
        try:
            chosen = record['selected']['pose']
            share = round(alignment(next(pose_matrix(p)[0] for p in record['poses'] if p.get('id') == chosen),
                                    item['failure']['tensile_axis']), 4)
        except (StopIteration, KeyError, TypeError, ValueError):
            pass
    chosen, sha = slice_file or data.get('sliced_file'), None
    if chosen:
        path = (job/chosen).resolve()
        if path.is_relative_to(job.resolve()) and path.is_file():
            with path.open('rb') as stream:
                sha = hashlib.file_digest(stream, 'sha256').hexdigest()
            found = presets(path)
            material, process = material or found[0], process or found[1]
        elif slice_file:
            raise ValueError('Expected a slice inside the job')
    binding = record.get('binding') if isinstance(record.get('binding'), dict) else {}
    entry = dict(kind=kind, result=result, alignment=share, sizes=sizes, material=material or binding.get('material'),
                 process=process or binding.get('process'), facts=facts, slice_sha256=sha, source=name)
    return next(r for r in reversed(rows(root, entry)) if all(r[k] == entry[k] for k in FIELDS))


def listed(root, kind=None, material=None):
    return [r for r in rows(root) if r['result'] in OBSERVED and (kind is None or r['kind'] == kind or
            (family(kind) and family(kind) == family(r['kind']))) and
            (material is None or material.casefold() in (r['material'] or '').casefold())]


def notices(root, kinds, fits):
    """Earlier results for the same feature types, newest first. The source job is never named."""
    types = {family(k) for k in kinds}-{None}
    alike = [r for r in rows(root) if r['result'] in OBSERVED and
             (family(r['kind']) in types or (fits and r['kind'] in ('fit', 'seal')))]
    return [f"Earlier {r['kind']} result, {r['result']}, in {r['material'] or 'unknown material'}"
            + (' with '+', '.join(f'{k} {v:g}' for k, v in r['sizes'].items()) if r['sizes'] else '')
            + f" — observed: {'; '.join(r['facts'])}. Informs only, never a pass" for r in alike[::-1][:SHOWN]]


def moment(text):
    return calendar.timegm(time.strptime(text, '%Y-%m-%d %H:%M:%S'))


def pending(root, now=None):
    """Prints without a saved result. A slice alone does not show that anything was printed."""
    saved = rows(root)
    db = root/'local/calibration.sqlite3'
    known = {}
    if db.exists():
        with closing(sqlite3.connect(db)) as conn:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='learnings'").fetchone():
                known = {k: moment(v) for k, v in conn.execute('SELECT source, max(recorded) FROM learnings GROUP BY source') if k}
    failed, waiting = dict(known), {}
    for row in saved:
        key = row['source'], row['slice_sha256']
        if row['result'] == 'sent':
            waiting[key] = row['recorded']
            if failed.get(row['source'], 0) > moment(row['recorded']):
                waiting.pop(key)
        else:
            waiting.pop(key, None)
    for row in saved:
        known[row['source']] = max(known.get(row['source'], 0), moment(row['recorded']))
    oldest = (time.time() if now is None else now)-RECENT_DAYS*86400
    sliced, jobs = [], root/'jobs'
    if jobs.is_dir() and not jobs.is_symlink():
        for job in jobs.iterdir():
            if job.is_symlink() or not (job/'review.json').is_file():
                continue
            times = [p.stat().st_mtime for pattern in ('*.gcode.3mf', '*/*.gcode.3mf') for p in job.glob(pattern) if p.is_file()]
            # A slice newer than the last saved result is a new print or revision to account for.
            if times and max(times) >= oldest and max(times) > known.get(job.name, -1)+1:
                sliced.append((max(times), job.name))
    names = [name for _, name in sorted(sliced, reverse=True)]
    return dict(printed=[dict(job=k[0], slice_sha256=k[1], sent=v) for k, v in waiting.items()],
                sliced=names[:SHOWN], more_sliced=len(names[SHOWN:]),
                next='Read the notes of each job. Save a result they already state. Mark a slice that was never printed '
                     'as not_printed. Ask only about a known print with no stated result, once, and save skipped if '
                     'the user passes.')


def main(argv=None):
    from .paths import ROOT
    parser = argparse.ArgumentParser(prog='python3 -m dtp lessons', description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    add = commands.add_parser('save', help='Store what one print taught')
    add.add_argument('job')
    add.add_argument('result', choices=RESULTS)
    add.add_argument('--kind', choices=TYPES, default='whole')
    add.add_argument('--fact', action='append', default=[], help='What was observed, without part names')
    add.add_argument('--size', action='append', default=[], metavar='NAME=MM', help='A size that governs the result')
    add.add_argument('--slice', help='Printed file inside the job, by default the reviewed slice')
    add.add_argument('--feature', help='Feature id in the mechanics record')
    add.add_argument('--material')
    add.add_argument('--process')
    show = commands.add_parser('list', help='Results by feature type and material')
    show.add_argument('--kind', choices=TYPES)
    show.add_argument('--material')
    commands.add_parser('pending', help='Prints and recent slices without a saved result')
    args = parser.parse_args(argv)
    try:
        if args.action == 'save':
            sizes = {k.strip(): float(v) for k, _, v in (s.rpartition('=') for s in args.size)}
            result = save(ROOT, args.job, args.result, args.kind, args.fact, sizes, args.slice, args.feature,
                          args.material, args.process)
        elif args.action == 'list':
            result = listed(ROOT, args.kind, args.material)
        else:
            result = pending(ROOT)
    except (OSError, ValueError, TypeError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0
