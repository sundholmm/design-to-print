"""Force and print orientation evidence. Alignment is a review cue, never a strength result."""
import argparse
import hashlib
import json
import math
import re
import sqlite3
import struct
import zipfile
from contextlib import closing
from pathlib import Path
from xml.etree import ElementTree as ET

VERSION = 1
KINDS = ('snap', 'clip', 'latch', 'hook', 'hinge', 'cantilever', 'bracket', 'mount', 'boss', 'other')
BENDING = {'snap', 'clip', 'latch', 'hook', 'hinge', 'cantilever'}
ELASTIC = {'snap', 'clip', 'latch'}
CASES = ('installation', 'operation', 'retention', 'removal', 'abuse', 'repeated', 'sustained')
# What a trial must have been exposed to before it can speak for a load that acts over cycles or time.
EXPOSURE = dict(repeated=('cycles',), sustained=('hours', 'temperature_c'))
ROLES = ('locate', 'carry', 'move', 'retain')
TRIAL_CHECKS = ('force', 'recovery', 'retention')
# Ways to meet the need that every plan compares before CAD, starting with doing without the feature.
ALTERNATIVES = dict(eliminate='doing without the feature', simpler_mechanism='a simpler mechanism',
                    standard_hardware='standard hardware', assembly_sequence='a different assembly sequence')
# An answer to a doubt says what settles it.
SETTLED = ('evidence', 'change', 'test')
MODES = ('tension', 'shear', 'torsion', 'combined', 'creep', 'unknown')
FUNCTION = ('purpose', 'contact', 'restraint', 'motion', 'assembly', 'environment')
CONVENIENCE = ('stability', 'first_layer', 'supports', 'accuracy', 'bridging', 'seam', 'scars',
               'warping', 'finish', 'cost')
SUPPORT = ('none', 'removable', 'inaccessible', 'unknown')
CHANGES = ('geometry', 'pose', 'load_path', 'material', 'process')
SECTION = ('root_thickness_mm', 'root_width_mm', 'bend_length_mm', 'root_radius_mm')
# A change to any of these makes the saved comparison stale.
DECISION = ('classification', 'exemption', 'status', 'experiment', 'function',
            'features', 'poses', 'selected', 'split', 'prior_failures')
HIGH, PARTIAL = .8, .35
# Below this share of a failed feature's alignment or strain, conditions count as different.
MILDER = .8
NAME = '[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}'
IDENTITY = [[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]]
GUIDE = 'docs/mechanics.md'
LIMITS = ('Alignment is the absolute dot product of the rotated unit tensile axis and bed Z. '
          'Near one it flags tension across layers. It is no stress, strength or safety factor and never a pass. '
          'Shear, torsion, combined loads, creep and unknowns need separate assessment and physical trials.')


def said(value):
    return (isinstance(value, str) and bool(value.strip())
            and value.strip().lower() not in ('unknown', 'pending', '?', 'tbd', 'todo'))


def num(value, low=0.):
    return type(value) in (int, float) and math.isfinite(value) and low <= value < 1e9


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vector(values):
    if (not isinstance(values, (list, tuple)) or len(values) != 3
            or not all(type(x) in (int, float) and math.isfinite(x) for x in values)):
        raise ValueError('Expected a finite 3-vector')
    return [float(x) for x in values]


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def unit(values):
    v = vector(values)
    scale = max(map(abs, v))
    if not scale:
        raise ValueError('Expected a nonzero direction')
    v = [x/scale for x in v]
    length = math.sqrt(dot(v, v))
    return [x/length for x in v]


def proper(matrix, tol=1e-6):
    """Accept only a rotation. Scale, shear and mirrors would change the part."""
    if not isinstance(matrix, (list, tuple)) or len(matrix) != 3:
        raise ValueError('Expected a 3 by 3 part-to-bed rotation')
    m = [vector(row) for row in matrix]
    a, b, c = m
    det = dot(a, [b[1]*c[2]-b[2]*c[1], b[2]*c[0]-b[0]*c[2], b[0]*c[1]-b[1]*c[0]])
    if abs(det-1) > tol or any(abs(dot(m[i], m[j])-(i == j)) > tol for i in range(3) for j in range(3)):
        raise ValueError('Transform is not a proper rotation')
    return m


def rotation(axis, degrees):
    """Rotate column vectors about an axis in part coordinates, right-handed."""
    if not num(degrees, -1e9):
        raise ValueError('Expected a finite angle in degrees')
    x, y, z = unit(axis)
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = 1-c
    return [[c+x*x*k, x*y*k-z*s, x*z*k+y*s],
            [y*x*k+z*s, c+y*y*k, y*z*k-x*s],
            [z*x*k-y*s, z*y*k+x*s, c+z*z*k]]


def compose(after, before):
    return [[dot(row, [before[k][j] for k in range(3)]) for j in range(3)] for row in after]


def alignment(matrix, tensile):
    """Share of a local tensile direction that crosses layers in this pose. Sign and length are irrelevant."""
    return min(1., abs(dot(proper(matrix)[2], unit(tensile))))


def band(value):
    return 'high' if value >= HIGH else 'partial' if value >= PARTIAL else 'low'


def angle_between(a, b):
    return math.degrees(math.acos(max(-1., min(1., dot(a, b)))))


def pose_matrix(pose):
    """Part-to-bed rotation and translation. Directions rotate without the translation."""
    if not isinstance(pose, dict):
        raise ValueError('Expected a pose record')
    built = None
    if 'axis' in pose or 'angle_deg' in pose:
        built = rotation(pose.get('axis'), pose.get('angle_deg'))
        if 'roll_deg' in pose:
            built = compose(rotation([0, 0, 1], pose['roll_deg']), built)
    if 'rotation' in pose:
        m = proper(pose['rotation'])
        if built and any(abs(m[i][j]-built[i][j]) > 1e-4 for i in range(3) for j in range(3)):
            raise ValueError('Rotation disagrees with its axis and angle')
    elif built:
        m = built
    else:
        raise ValueError('Expected a rotation or an axis and angle')
    return m, vector(pose.get('translation_mm', [0, 0, 0]))


def room(clearance_mm, travel):
    return 'unknown' if clearance_mm is None else 'sufficient' if clearance_mm >= travel-1e-9 else 'insufficient'


def snap_motion(opening_mm, hook_span_mm, seated_span_mm=None, clearance_mm=None, sides=2,
                contact_mm=None, tip_mm=None, tip_clearance_mm=None):
    """Inward travel per side to pass an opening, at the contact point and at the free tip.

    A straight uniform arm pushed at its contact point stays straight beyond it, so the tip moves
    (3 tip - contact) / (2 contact) times as far. Room to move says nothing about elastic recovery."""
    if not (num(opening_mm, 1e-6) and num(hook_span_mm, 1e-6) and sides in (1, 2)
            and (seated_span_mm is None or num(seated_span_mm, 1e-6))
            and all(x is None or num(x) for x in (clearance_mm, tip_clearance_mm))
            and (contact_mm is None) == (tip_mm is None)
            and (contact_mm is None or (num(contact_mm, 1e-6) and num(tip_mm, contact_mm)))):
        raise ValueError('Expected positive spans in mm, one or two deflecting sides and a tip no nearer the root than the contact point')
    travel = max(0., (hook_span_mm-opening_mm)/sides)
    seated = None if seated_span_mm is None else round(max(0., (seated_span_mm-opening_mm)/sides), 4)
    result = dict(insertion_travel_mm=round(travel, 4), sides=sides, geometric_clearance=room(clearance_mm, travel),
                  seated_interference_mm=seated, elastic_capacity='unverified',
                  limits='Geometric room only. Elastic recovery, retention and cracking need a matched physical trial.')
    if contact_mm is not None:
        tip = travel*(3*tip_mm-contact_mm)/(2*contact_mm)
        result.update(tip_travel_mm=round(tip, 4), tip_clearance=room(clearance_mm if tip_mm == contact_mm else tip_clearance_mm, tip))
    return result


def family(kind):
    """Feature types that fail alike share one history. Other matches nothing."""
    return 'bending' if kind in BENDING else kind if kind in KINDS[:-1] else None


def strain(section, travel_mm):
    """Outer-fibre strain of a straight rectangular cantilever at this tip travel. A screening number, not a limit."""
    t, length = section.get('root_thickness_mm'), section.get('bend_length_mm')
    return round(1.5*t*travel_mm/length**2, 5) if num(t, 1e-6) and num(length, 1e-6) and num(travel_mm) else None


def magnitude(value):
    """A positive value or a justified range, with a unit. Anything else is unknown."""
    if not isinstance(value, dict) or not said(value.get('unit')):
        return False
    if 'value' in value:
        return num(value['value'], 1e-9)
    r = value.get('range')
    return (isinstance(r, list) and len(r) == 2 and all(num(x) for x in r) and r[0] < r[1]
            and said(value.get('basis')))


def compare(record):
    """Risk at every critical feature in every pose. Nothing is averaged and no pose is crowned."""
    features = [f for f in record.get('features') or [] if isinstance(f, dict)]
    current = next((pose_matrix(p)[0][2] for p in record['poses'] if p.get('role') == 'current'), None)
    rows = []
    for pose in record['poses']:
        m, t = pose_matrix(pose)
        row = dict(pose=pose.get('id'), datum=pose.get('datum'), rotation=m, translation_mm=t,
                   layer_normal_part=m[2], feasible=pose.get('feasible') is True,
                   support=pose.get('support'), features={}, conflicts=[], unassessed=[])
        if current:
            row['tilt_deg'] = round(angle_between(m[2], current), 3)
        if not row['feasible']:
            row['conflicts'].append('infeasible: '+str(pose.get('reason') or 'no reason recorded'))
        elif pose.get('support') == 'inaccessible':
            row['conflicts'].append('inaccessible support at '+str(pose.get('support_where') or 'an unnamed feature'))
        elif pose.get('support') not in ('none', 'removable'):
            row['unassessed'].append('support access unknown')
        for f in features:
            failure = f.get('failure') if isinstance(f.get('failure'), dict) else {}
            mode, critical = failure.get('mode'), f.get('critical') is True
            entry = dict(critical=critical, mode=mode)
            try:
                entry['bed_mm'] = [round(dot(m[i], vector(f['location_mm']))+t[i], 4) for i in range(3)]
            except (KeyError, ValueError):
                pass
            try:
                share = alignment(m, failure['tensile_axis']) if mode in ('tension', 'combined') else None
            except (KeyError, ValueError):
                share = None
            if share is not None:
                entry.update(alignment=round(share, 4), flag=band(share))
                if critical and band(share) == 'high':
                    row['conflicts'].append(f"{f.get('id')} tension crosses layers ({share:.2f})")
            if critical and (share is None or mode != 'tension'):
                row['unassessed'].append(f"{f.get('id')} {mode or 'unknown'} outside the alignment indicator")
            row['features'][str(f.get('id'))] = entry
        rows.append(row)
    return dict(method='mechanics-v1', poses=rows, conflict_free=[r['pose'] for r in rows if not r['conflicts']],
                statement='Compare every row. A clean row is a candidate for review, never a winner by default.',
                limits=LIMITS)


def signature(record):
    data = {k: record.get(k) for k in DECISION}
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def stl_points(data):
    count = int.from_bytes(data[80:84], 'little') if len(data) >= 84 else -1
    if count < 1 or count > 200000 or len(data) != 84+50*count:
        raise ValueError('Expected a binary STL up to 200000 triangles')
    return [p for i in range(count) for p in struct.iter_unpack('<3f', data[96+50*i:132+50*i])]


def rotated_match(part, export, matrix, tol=.01):
    """Compare sorted coordinates per bed axis after rotation. Symmetric parts still need a visual check."""
    m = proper(matrix)
    a = [[dot(row, p) for row in m] for p in stl_points(part)]
    b = stl_points(export)
    if len(a) != len(b):
        return False
    for axis in range(3):
        u, v = sorted(p[axis] for p in a), sorted(p[axis] for p in b)
        if any(abs((x-u[0])-(y-v[0])) > tol for x, y in zip(u, v)):
            return False
    return True


def slice_objects(path, plate):
    """Read each placed object's rotation from a Studio archive. Unreadable rotations stay None."""
    def matrix(text):
        if text is None:
            return IDENTITY, [0., 0., 0.]
        v = [float(x) for x in text.split()]
        if len(v) != 12 or not all(map(math.isfinite, v)):
            raise ValueError('Unexpected transform')
        # 3MF stores row vectors. Transpose for column vectors.
        return [[v[0], v[3], v[6]], [v[1], v[4], v[7]], [v[2], v[5], v[8]]], v[9:]

    with zipfile.ZipFile(path) as archive:
        sizes = {entry.filename: entry.file_size for entry in archive.infolist()}
        names = ('3D/3dmodel.model', 'Metadata/model_settings.config', 'Metadata/project_settings.config')
        if any(sizes.get(n, 0) > 64*1024**2 for n in names):
            raise ValueError('Oversized archive metadata')
        model = ET.fromstring(archive.read(names[0]))
        config = ET.fromstring(archive.read(names[1]))
        settings = json.loads(archive.read(names[2])) if names[2] in sizes else None

    def fields(node):
        return {m.get('key'): m.get('value') for m in node.findall('metadata') if m.get('key')}
    described = {obj.get('id'): fields(obj) for obj in config.findall('object')}
    plates = config.findall('plate')
    wanted = None
    for node in plates:
        if fields(node).get('plater_id') == str(plate):
            wanted = [fields(i).get('object_id') for i in node.findall('model_instance')]
    if wanted is None and len(plates) > 1:
        raise ValueError('Selected plate not found')
    parts = {}
    for obj in model.findall('.//{*}resources/{*}object'):
        parts[obj.get('id')] = [matrix(c.get('transform'))[0] for c in obj.findall('.//{*}component')]
    rows = []
    for item in model.findall('.//{*}build/{*}item'):
        oid = item.get('objectid')
        if (wanted is not None and oid not in wanted) or item.get('printable') == '0':
            continue
        meta = described.get(oid, {})
        row = dict(name=meta.get('name'), rotation=None,
                   overrides={k: v for k, v in meta.items() if k not in ('name', 'extruder')})
        try:
            placed, shift = matrix(item.get('transform'))
            inner = parts.get(oid) or [IDENTITY]
            total = [proper(compose(placed, m), 1e-4) for m in inner]
            if all(angle_between(m[2], total[0][2]) < .01 and angle_between(m[0], total[0][0]) < .01 for m in total):
                row.update(rotation=total[0], translation_mm=shift)
        except ValueError:
            pass
        rows.append(row)
    return rows, settings


def history(root, entry=None, kind=None):
    """Private failure history by feature type and conditions. The source job is kept for audit and never matched."""
    folder = root/'local'
    db = folder/'calibration.sqlite3'
    if folder.is_symlink() or db.is_symlink():
        raise ValueError('Private directory must be local')
    if entry is None and not db.exists():
        return []
    if entry is not None:
        folder.mkdir(mode=0o700, exist_ok=True)
    fields = ('kind', 'mode', 'alignment', 'strain', 'travel_mm', 'section', 'material', 'process',
              'facts', 'hypotheses', 'source')
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS learnings (
            id INTEGER PRIMARY KEY, recorded TEXT DEFAULT CURRENT_TIMESTAMP, kind TEXT NOT NULL, mode TEXT,
            alignment REAL, strain REAL, travel_mm REAL, section TEXT NOT NULL, material TEXT, process TEXT,
            facts TEXT NOT NULL, hypotheses TEXT NOT NULL, source TEXT)""")
        if entry is not None:
            row = {k: json.dumps(v) if k in ('section', 'facts', 'hypotheses') else v for k, v in entry.items()}
            conn.execute('INSERT INTO learnings(%s) VALUES(%s)' % (','.join(fields), ','.join('?'*len(fields))),
                         [row.get(k) for k in fields])
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute('SELECT * FROM learnings ORDER BY id')]
    for row in rows:
        row.update({k: json.loads(row[k]) for k in ('section', 'facts', 'hypotheses')})
    return [r for r in rows if kind is None or family(r['kind']) == family(kind)]


def mismatch(trial, feature, share, binding, travel, artifact):
    """Reasons a physical trial cannot stand for this feature, pose, material and process."""
    reasons = []
    observed = artifact(trial.get('observation'))
    if not observed or digest(observed) != trial.get('sha256'):
        reasons.append('observation missing or changed since it was recorded')
    covers = set()
    equal = trial.get('equivalence')
    if (isinstance(equal, dict) and said(equal.get('reason')) and artifact(equal.get('evidence'))
            and isinstance(equal.get('covers'), list)):
        covers = set(equal['covers']) & {'material', 'process', 'pose', 'section'}
    for key in ('material', 'process'):
        if key not in covers and (not said(binding.get(key)) or trial.get(key) != binding.get(key)):
            reasons.append(key+' differs')
    if share is not None and 'pose' not in covers and (
            not num(trial.get('alignment')) or abs(trial['alignment']-share) > .05):
        reasons.append('pose differs')
    if feature.get('kind') in BENDING and 'section' not in covers:
        now = feature.get('section') if isinstance(feature.get('section'), dict) else {}
        then = trial.get('section') if isinstance(trial.get('section'), dict) else {}
        if any(not num(now.get(k)) or not num(then.get(k)) or abs(now[k]-then[k]) > .05 for k in SECTION):
            reasons.append('section differs')
    if travel is not None and (not num(trial.get('travel_mm')) or trial['travel_mm'] < travel-.02):
        reasons.append(f'tested travel below the required {travel:.2f} mm')
    return reasons


def approach_gaps(note):
    """What the comparison of ways to meet the need still lacks, named one by one."""
    gaps = [] if said(note.get('must_do')) else ['what the assembly must do']
    lists = [note.get(k) for k in ('fixed', 'inherited')]
    if not all(isinstance(x, list) and all(said(i) for i in x) for x in lists) or not lists[0]:
        gaps.append('at least one fixed constraint, and the inherited ones as a list')
    options = [o if isinstance(o, dict) else {} for o in note.get('options')] if isinstance(note.get('options'), list) else []
    names = []
    for o in options:
        label = o['name'].strip() if said(o.get('name')) else 'an unnamed option'
        absent = [k for k in ('name', 'access', 'maintenance', 'consequence') if not said(o.get(k))]
        if o.get('kind') not in (*ALTERNATIVES, 'current'):
            absent.insert(0, 'a kind among '+', '.join((*ALTERNATIVES, 'current')))
        if absent:
            gaps.append(f"{label} lacks {', '.join(absent)}")
        else:
            names.append(o['name'])
    kinds = [o.get('kind') for o in options]
    gaps += [f'{words} as an option of kind {kind}' for kind, words in ALTERNATIVES.items() if kind not in kinds]
    if note.get('decision') not in names:
        gaps.append('a decision naming one of the complete options')
    if not said(note.get('reason')):
        gaps.append('the reason for the decision')
    return gaps, names


def snap_like(item):
    name = str(item.get('name', '')) if isinstance(item, dict) else ''
    return isinstance(item, dict) and ('snap' in item or re.search(
        r'\b(?:snap(?:s|fit|ping)?|clips?|latch(?:es)?)\b', name, re.I) is not None)


def review(data, artifact, stage, root=None, job=None):
    """Return errors, notices and the pose table for preflight, design or check. Bookkeeping only."""
    try:
        return inspect(data, artifact, stage, root, job)
    except (TypeError, KeyError, AttributeError, IndexError, ValueError):
        # A malformed record must hold the job, never crash the gate or pass by accident.
        return ['invalid mechanics record structure'], [], None


def inspect(data, artifact, stage, root, job):
    errors, notices = [], []
    # Sheet metal has no layers, print pose or slice. Function, loads and the approach critique still apply.
    sheet = data.get('job_type') == 'sheet_metal'
    plan = data.get('fit_plan') if isinstance(data.get('fit_plan'), dict) else {}
    interfaces = [i for i in plan.get('interfaces') or [] if isinstance(i, dict)] if isinstance(plan.get('interfaces'), list) else []
    snaps = [str(i.get('name')) for i in interfaces if snap_like(i)]
    for reason in data.get('approvals_invalidated') or []:
        errors.append(f'approval invalidated — {reason}. Start a separate revision')
    record = data.get('mechanics')
    if record is None:
        if data.get('schema') == 3:
            errors.append('classify the part as functional or decorative before CAD (mechanics record missing)')
        elif 'schema' in data and snaps:
            errors.extend(f'{name} needs a force and orientation record per {GUIDE}' for name in snaps)
        else:
            notices.append('Legacy review has no force and orientation record. Add one before changing or releasing a functional part.')
        return errors, notices, None
    if not isinstance(record, dict) or record.get('version') != VERSION:
        return errors+['unsupported mechanics record version'], notices, None
    kind = record.get('classification')
    if kind == 'decorative':
        reason = record.get('exemption')
        if not said(reason) or len(reason.strip()) < 12:
            errors.append('decorative exemption needs a short reason')
        if snaps or record.get('features'):
            errors.append('decorative exemption conflicts with a declared loaded feature')
        return errors, notices, None
    if kind != 'functional':
        return errors+['classify the part as functional or decorative before CAD (function pending)'], notices, None

    coupon = plan.get('kind') == 'coupon'
    exploratory = record.get('status') == 'exploratory'
    tolerant = exploratory and (stage != 'check' or coupon)

    def gap(text):
        (notices if tolerant else errors).append(text)

    def risk(text):
        # A coupon is how a risky pose gets tested. A full part must not rely on it untested.
        (notices if tolerant or coupon else errors).append(text)

    if record.get('status') not in ('provisional', 'exploratory'):
        errors.append('set mechanics status to provisional or exploratory')
    if exploratory:
        if not said(record.get('experiment')):
            errors.append('exploratory design needs the experiment that will resolve it')
        if stage == 'check' and not coupon:
            errors.append('exploratory design cannot pass full-part review')
        notices.append('Exploratory. Not production ready. Experiment needed — '+str(record.get('experiment')))
    function = record.get('function') if isinstance(record.get('function'), dict) else {}
    for key in FUNCTION:
        if not isinstance(function.get(key), str) or not function[key].strip():
            errors.append(f'record intended {key}')
        elif not said(function[key]):
            gap(f'{key} unknown')

    features = record.get('features')
    if not isinstance(features, list) or not features or not all(isinstance(f, dict) for f in features):
        return errors+['list every loaded feature with its load cases'], notices, None
    ids, loads = set(), {}
    for f in features:
        fid = f.get('id')
        if not isinstance(fid, str) or not re.fullmatch(NAME, fid) or fid in ids:
            errors.append('each loaded feature needs a unique simple id')
            continue
        ids.add(fid)
        critical = f.get('critical')
        if f.get('kind') not in KINDS or type(critical) is not bool or not said(f.get('where')):
            errors.append(f'{fid} needs a kind, a critical flag and where it sits')
        roles = f.get('roles')
        if not isinstance(roles, list) or not roles or set(roles)-set(ROLES):
            if critical is True:
                gap(f"{fid} needs its roles among {', '.join(ROLES)}")
        elif 'move' in roles and set(roles) & {'locate', 'carry'}:
            notices.append(f'{fid} must flex and also {" and ".join(r for r in roles if r in ("locate", "carry"))}. '
                           'Compliance and stiffness pull apart. Compare separate parts or materials and check the fit and load path of each new joint.')
        cases = set()
        rows = f.get('loads') if isinstance(f.get('loads'), list) else []
        for load in rows:
            lid = load.get('id') if isinstance(load, dict) else None
            if not isinstance(lid, str) or not re.fullmatch(NAME, lid) or lid in loads:
                errors.append(f'{fid} loads need unique simple ids')
                continue
            loads[lid] = fid
            if (load.get('case') not in CASES or type(load.get('critical')) is not bool
                    or load.get('confidence') not in ('high', 'medium', 'low')):
                errors.append(f'{fid} {lid} needs a load case, critical flag and confidence')
            cases.add(load.get('case'))
            unknown = [k for k in ('region', 'restraint', 'repetition', 'consequence') if not said(load.get(k))]
            try:
                unit(load.get('direction'))
            except ValueError:
                unknown.append('direction in part coordinates')
            if not magnitude(load.get('magnitude')):
                unknown.append('magnitude or displacement with units')
            if load.get('source') not in ('measured', 'derived', 'estimated', 'published'):
                unknown.append('source')
            if unknown:
                (gap if load.get('critical') is not False else notices.append)(
                    f'{fid} {lid} unknown — '+'; '.join(unknown))
        if critical is True:
            needed = ('installation', 'retention') if f.get('kind') in ELASTIC else ()
            if not any(isinstance(load, dict) and load.get('critical') is True for load in rows):
                gap(f'{fid} needs at least one critical load case')
            elif missing := [c for c in needed if c not in cases]:
                gap(f'{fid} needs load cases for '+' and '.join(missing))
        failure = f.get('failure') if isinstance(f.get('failure'), dict) else {}
        mode = failure.get('mode')
        if mode not in MODES:
            errors.append(f'{fid} needs a failure mode')
            continue
        if sheet:
            if not said(failure.get('location')):
                gap(f'{fid} needs the likely location of failure')
        elif not said(failure.get('location')) or not said(failure.get('interface')):
            gap(f'{fid} needs the likely fracture location and the interface that could open or shear')
        if mode == 'unknown':
            gap(f'{fid} failure mode unknown')
        if sheet:
            continue
        axis = None
        if mode in ('tension', 'combined'):
            try:
                axis = unit(failure.get('tensile_axis'))
            except ValueError:
                gap(f'{fid} needs the local tensile axis at the likely fracture. A push direction alone can pick the worst pose')
        if mode in ('shear', 'torsion', 'combined', 'creep'):
            notices.append(f'{fid} {mode} is outside the alignment indicator. Assess it separately.')
            if stage != 'preflight' and critical is True and not artifact(f.get('assessment')):
                gap(f'{fid} needs a separate {mode} assessment')
        if axis and f.get('kind') in BENDING:
            for load in rows:
                try:
                    if (isinstance(load, dict) and load.get('case') in ('installation', 'removal')
                            and abs(dot(axis, unit(load.get('direction')))) > .95):
                        notices.append(f"{fid} tensile axis parallels the {load.get('id')} push. In a cantilever the root tension runs along the arm. Confirm the axis.")
                except ValueError:
                    pass
    if errors and len(ids) != len(features):
        return errors, notices, None

    critical = [f for f in features if f.get('critical') is True]
    if not critical:
        errors.append('a functional part needs at least one critical feature. Use a decorative exemption if nothing is loaded')
    approach = record.get('approach') if isinstance(record.get('approach'), dict) else {}
    lacking, names = approach_gaps(approach)
    # Exploratory work is where a design starts, so nothing here waits for a later stage.
    if critical and lacking:
        errors.append('compare ways to meet the need before CAD (approach record). '+(
            'Missing — '+'; '.join(lacking) if set(approach)-{'doubts'} else
            'Restate what the assembly must do, separate fixed constraints from those inherited from an earlier design and compare '
            'doing without the feature, a simpler mechanism, standard hardware and a different assembly sequence with access, '
            'maintenance and the consequence of failure'))
    # Someone must try to find the flaw. A doubt reopens the comparison exactly as a failure does and needs an answer.
    answered = set()
    doubts = approach.get('doubts') or []
    doubts = doubts if isinstance(doubts, list) else [doubts]
    for doubt in doubts:
        if (isinstance(doubt, dict) and said(doubt.get('doubt')) and said(doubt.get('response'))
                and doubt.get('settled_by') in SETTLED):
            answered.add(doubt.get('failure'))
        else:
            text = doubt.get('doubt') if isinstance(doubt, dict) else doubt
            named = f' — {text.strip()}' if said(text) else ''
            errors.append(f'open doubt about the approach{named}. Answer it and say whether evidence, a change or a test '
                          'settles it before the next revision')
    if critical and not lacking:
        if any(o.get('name') == approach['decision'] and o.get('kind') == 'eliminate' for o in approach['options']):
            errors.append(f"the approach chose to do without the feature, yet {', '.join(f['id'] for f in critical)} is still recorded as critical. "
                'Remove what was dropped or choose the option that keeps it')
        if not doubts:
            errors.append('the chosen approach has no recorded critique. Argue against it as a reviewer looking for flaws would '
                'and record each objection as a doubt with its answer')
        elif not any(isinstance(d, dict) and d.get('favours') in names and d.get('favours') != approach['decision'] for d in doubts):
            errors.append('the critique never argues for an alternative. Record at least one objection that favours a compared option '
                'other than the chosen one')
    if sheet:
        if critical:
            notices.append('Strength and stiffness of the bent part are not checked. Assess the critical loads separately')
        return errors, notices, None
    poses = record.get('poses')
    table, by_id = None, {}
    if not isinstance(poses, list) or not poses or not all(isinstance(p, dict) for p in poses):
        if critical or poses:
            gap('compare the current pose with a tilt near 45° and a side pose near 90°')
        poses = []
    else:
        for pose in poses:
            pid = pose.get('id')
            if not isinstance(pid, str) or not re.fullmatch(NAME, pid) or pid in by_id:
                errors.append('each pose needs a unique simple id')
                continue
            try:
                by_id[pid] = pose_matrix(pose)[0]
            except ValueError as exc:
                errors.append(f'{pid} has an invalid transform — {exc}')
                continue
            if not said(pose.get('datum')):
                errors.append(f'{pid} needs its angle defined from a named datum')
            if pose.get('feasible') is False:
                if not said(pose.get('reason')):
                    errors.append(f'{pid} needs the reason it is infeasible')
            elif pose.get('feasible') is not True or pose.get('support') not in SUPPORT:
                errors.append(f'{pid} needs feasibility and a support assessment')
            else:
                if pose['support'] != 'none' and not said(pose.get('support_where')):
                    gap(f'{pid} needs the support location and removal access')
                if pose['support'] == 'unknown':
                    gap(f'{pid} support access unknown')
                notes = pose.get('convenience') if isinstance(pose.get('convenience'), dict) else {}
                if absent := [k for k in CONVENIENCE if not said(notes.get(k))]:
                    gap(f'{pid} comparison lacks '+' '.join(absent))
        if len(by_id) == len(poses):
            if sum(p.get('role') == 'current' for p in poses) != 1:
                errors.append('mark exactly one pose as the current pose')
            else:
                table = compare(record)
                tilts = [row['tilt_deg'] for row in table['poses']]
                if critical and not (
                        any(30 <= t <= 60 or 120 <= t <= 150 for t in tilts) and any(75 <= t <= 105 for t in tilts)):
                    gap('compare a tilt near 45° and a side pose near 90° from the current pose or list them as infeasible with the reason')

    selected = record.get('selected')
    chosen = None
    if not isinstance(selected, dict):
        if critical:
            gap('select a provisional pose with reasons or mark the design exploratory')
    elif selected.get('pose') not in by_id:
        errors.append('selected pose is not among the compared poses')
    else:
        chosen = selected['pose']
        pose = next(p for p in poses if p.get('id') == chosen)
        if absent := [k for k in ('rationale', 'mitigation', 'next_check') if not said(selected.get(k))]:
            gap('selected pose needs '+' '.join(absent))
        if selected.get('controlling_load') not in loads or selected.get('weakest') not in ids:
            gap('selected pose needs the controlling load id and the weakest feature id')
        rejected = selected.get('rejected') if isinstance(selected.get('rejected'), dict) else {}
        if absent := [p for p in by_id if p != chosen and not said(rejected.get(p))]:
            gap('record why these poses are rejected — '+' '.join(absent))
        if pose.get('feasible') is not True:
            errors.append(f'selected pose {chosen} is recorded as infeasible')
        elif pose.get('support') == 'inaccessible':
            errors.append(f"selected pose {chosen} needs inaccessible support at {pose.get('support_where')}. "
                          'Low tensile alignment alone cannot select it')

    if table and critical and not table['conflict_free']:
        conflict = ' | '.join(f"{row['pose']}: {'; '.join(row['conflicts'])}" for row in table['poses'])
        split = record.get('split') if isinstance(record.get('split'), dict) else {}
        options = split.get('options') if isinstance(split.get('options'), list) else []
        complete = (options and all(isinstance(o, dict) and all(said(o.get(k)) for k in
                    ('name', 'joint', 'fit', 'load_path', 'access', 'replacement')) for o in options)
                    and split.get('decision') in ('one_piece', 'split') and said(split.get('reason'))
                    and (stage == 'preflight' or artifact(split.get('evidence'))))
        if not complete:
            gap(f'no pose is free of conflicts ({conflict}). Compare a split with a separately oriented '
                'clip and sleeve or a standard fastener and record the joint fit load path access and replacement')
        elif split['decision'] == 'split' and stage != 'preflight' and not coupon:
            errors.append('a split was chosen. Build the pieces as separate revisions and treat the joint as an unverified fit')
        notices.append(f'Every pose carries a conflict — {conflict}.')

    objects = record.get('objects') if isinstance(record.get('objects'), list) else []
    objects = [o for o in objects if isinstance(o, dict)]

    def pose_of(feature):
        named = [o for o in objects if o.get('name') == feature.get('object')] or objects[:1]
        return named[0].get('pose', chosen) if named else chosen

    binding = record.get('binding') if isinstance(record.get('binding'), dict) else {}
    trials = [t for t in record.get('physical') or [] if isinstance(t, dict)] if isinstance(record.get('physical'), list) else []
    capacity, fit_only = {}, []
    for f in critical:
        fid, row = f['id'], None
        share = None
        if table and pose_of(f) in by_id:
            entry = next(r for r in table['poses'] if r['pose'] == pose_of(f))['features'][fid]
            share = entry.get('alignment')
        travel = None
        section = f.get('section') if isinstance(f.get('section'), dict) else {}
        if f.get('kind') in ELASTIC and stage != 'preflight':
            motion = f.get('motion') if isinstance(f.get('motion'), dict) else {}
            try:
                result = snap_motion(**{k: motion.get(k) for k in ('opening_mm', 'hook_span_mm', 'seated_span_mm', 'clearance_mm',
                                                                   'contact_mm', 'tip_mm', 'tip_clearance_mm')},
                                     sides=motion.get('sides', 2))
            except (ValueError, TypeError):
                gap(f'{fid} needs opening and hook spans in mm to derive insertion travel')
                result = None
            if result:
                travel = result['insertion_travel_mm']
                row = result
                if result['geometric_clearance'] != 'sufficient':
                    gap(f"{fid} geometric clearance {result['geometric_clearance']} for {travel:.2f} mm travel per side")
                if 'tip_travel_mm' not in result:
                    gap(f'{fid} needs the distances from the root to the contact point and to the free tip to follow the whole arm')
                elif result['tip_clearance'] != 'sufficient':
                    gap(f"{fid} tip clearance {result['tip_clearance']} for {result['tip_travel_mm']:.2f} mm tip travel. "
                        f'The tip can run out of room before the contact point has moved {travel:.2f} mm')
                if not artifact(f.get('motion_review')):
                    gap(f'{fid} needs slot interference and motion evidence from first contact through engagement and release')
                if result['seated_interference_mm']:
                    notices.append(f"{fid} stays deflected {result['seated_interference_mm']:.2f} mm per side when seated. Check creep heat and retention.")
                    if not any(isinstance(load, dict) and load.get('case') == 'sustained' and load.get('critical') is True
                               for load in f.get('loads') or []):
                        gap(f'{fid} stays deflected when seated. Add a critical sustained load case')
                for item in interfaces:
                    snap = item.get('snap') if isinstance(item.get('snap'), dict) else None
                    if snap and item.get('name') == f.get('interface') and num(snap.get('travel_mm')) and snap['travel_mm'] < travel-1e-6:
                        errors.append(f"{fid} declared snap travel {snap['travel_mm']:.2f} mm is below the {travel:.2f} mm derived from the spans")
        if stage != 'preflight':
            if not artifact(f.get('sections')):
                gap(f'{fid} needs section evidence at the likely fracture')
            if f.get('kind') in BENDING:
                if any(not num(section.get(k)) for k in SECTION) or not num(section.get('root_thickness_mm'), 1e-6):
                    gap(f'{fid} needs root thickness width radius and bend length from the actual sections')
                elif not section['root_radius_mm']:
                    notices.append(f'{fid} has a sharp root. Compare a blend that keeps clearance.')
                for item in interfaces:
                    snap = item.get('snap') if isinstance(item.get('snap'), dict) else None
                    if snap and item.get('name') == f.get('interface'):
                        for key in ('root_thickness', 'root_width'):
                            cad = snap.get(key, {}).get('cad_mm') if isinstance(snap.get(key), dict) else None
                            if num(cad) and num(section.get(key+'_mm')) and abs(cad-section[key+'_mm']) > .011:
                                errors.append(f'{fid} {key} disagrees with the snap section record')
        passed, why = [], []
        for trial in trials:
            if trial.get('feature') != fid:
                continue
            if trial.get('result') == 'failed':
                errors.append(f'{fid} failed physical trial')
            elif trial.get('result') == 'passed' and stage != 'preflight':
                reasons = mismatch(trial, f, share, binding, travel, artifact)
                (why.extend if reasons else passed.append)(reasons or trial)
        capacity[fid] = dict(alignment=share, flag=None if share is None else band(share),
                             geometric_clearance=row['geometric_clearance'] if row else 'not applicable',
                             insertion_travel_mm=travel, strain=strain(section, travel),
                             elastic_capacity='matched physical pass' if passed else 'unverified')
        if share is not None and band(share) == 'high' and not passed:
            better = sorted((bool(r['conflicts']), r['features'][fid]['alignment'], r['pose'], r['conflicts'])
                            for r in table['poses'] if r['feasible'] and r['features'][fid].get('alignment', 1) < PARTIAL)
            advice = 'No listed pose lowers it. Compare a split'
            if better:
                advice = f'Pose {better[0][2]} lowers it to {better[0][1]:.2f}'
                if better[0][0]:
                    advice += f" but has its own conflict ({'; '.join(better[0][3])}). Compare a split"
            risk(f"{fid} root tension crosses layers in pose {pose_of(f)} (alignment {share:.2f}). {advice}. "
                 'A large bed face or clean slice does not offset this. Select another pose or pass a matched coupon in this pose')
        if stage == 'check' and not coupon:
            reason = ' ('+'; '.join(dict.fromkeys(why))+')' if why else ''
            for load in f.get('loads') or []:
                if not isinstance(load, dict) or load.get('critical') is not True:
                    continue
                covering = [t for t in passed if load.get('id') in (t.get('loads') or [])]
                needed = EXPOSURE.get(load.get('case'), ())
                if not covering:
                    errors.append(f"{fid} {load.get('id')} needs a matching passed physical trial{reason}")
                elif needed and not any(isinstance(t.get('exposure'), dict) and all(num(t['exposure'].get(k), -273.15 if k == 'temperature_c' else 1e-9)
                                                                                   for k in needed) for t in covering):
                    errors.append(f"{fid} {load.get('id')} is a {load.get('case')} load. A trial that fits shows fit under the tested conditions only. "
                                  f"Record the {' and '.join(needed)} of a representative trial")
                elif not needed:
                    fit_only.append(load.get('id'))
            if f.get('kind') in ELASTIC and not all(any((t.get('checks') or {}).get(k) == 'passed' for t in passed)
                                                    for k in TRIAL_CHECKS):
                errors.append(f'{fid} needs insertion force, recovery and retention checked separately in a matching trial{reason}')

    if root is not None and critical:
        from . import lessons
        try:
            notices.extend(lessons.notices(root, [f.get('kind') for f in critical], bool(interfaces) or any(
                {'locate', 'retain'} & set(f['roles']) for f in critical if isinstance(f.get('roles'), list))))
        except (OSError, ValueError, TypeError, sqlite3.Error):
            notices.append('Earlier print results unreadable')
        try:
            earlier = history(root)
        except (OSError, ValueError, sqlite3.Error):
            earlier = []
            errors.append('failure history unreadable')
        cited = {r.get('failure'): r for r in record.get('prior_failures') or [] if isinstance(r, dict)} \
            if isinstance(record.get('prior_failures'), list) else {}
        for row in earlier:
            # Match on feature type and severity only. Nothing here may depend on which part failed.
            alike = [f['id'] for f in critical if family(f.get('kind')) and family(f.get('kind')) == family(row['kind'])]
            if not alike:
                continue
            seen = ', '.join(f"{k} {row[k]:g}" for k in ('alignment', 'strain') if num(row.get(k)))
            notices.append(f"Earlier {row['kind']} failure {row['id']} in {row['material'] or 'unknown material'}"
                           f"{' at '+seen if seen else ''} — observed: {(row['facts'] or ['no observation recorded'])[0]}")
            if not [fid for fid in alike if not any(num(capacity[fid].get(k)) and num(row.get(k))
                                                    and capacity[fid][k] < row[k]*MILDER for k in ('alignment', 'strain'))]:
                continue
            ref = cited.get(row['id'])
            changed = ref.get('changed') if ref and isinstance(ref.get('changed'), list) else []
            if (not ref or not said(ref.get('explanation')) or not changed or set(changed)-set(CHANGES)
                    or (stage != 'preflight' and not artifact(ref.get('comparison')))):
                errors.append(f"earlier {row['kind']} failure {row['id']} under similar conditions needs a comparison "
                              f"and what changed ({', '.join(alike)})")
            elif row['id'] not in answered:
                errors.append(f"earlier {row['kind']} failure {row['id']} under similar conditions reopens the approach. "
                              'Answer it as a doubt in the approach comparison')
            elif not set(changed)-{'material', 'process'} and not coupon and not (
                    capacity and all(v['elastic_capacity'] != 'unverified' for v in capacity.values())):
                errors.append(f"a different material or process alone does not clear failure {row['id']}. "
                              'Change geometry pose or load path or pass a matched coupon first')


    if stage == 'preflight':
        return errors, notices, table
    for key in ('material', 'process'):
        if not said(binding.get(key)):
            gap(f'bind the intended {key}')
    names = set()
    if not objects:
        errors.append('bind each printed object to its mesh and pose')
    for o in objects:
        name = o.get('name')
        if not said(name) or name in names:
            errors.append('each printed object needs a unique name')
            continue
        names.add(name)
        mesh = artifact(o.get('mesh'))
        if not mesh or mesh.suffix.lower() != '.stl' or digest(mesh) != o.get('sha256'):
            errors.append(f'{name} needs its matching part mesh')
        if o.get('pose', chosen) not in by_id or type(o.get('count', 1)) is not int or o.get('count', 1) < 1:
            errors.append(f'{name} needs a compared pose and an instance count')
        if 'export' in o:
            export = artifact(o.get('export'))
            try:
                if (not mesh or not export or digest(export) != o.get('export_sha256')
                        or not rotated_match(mesh.read_bytes(), export.read_bytes(), o.get('export_rotation'))):
                    raise ValueError
            except (ValueError, OSError):
                errors.append(f'{name} rotated export does not match its part mesh and recorded rotation')
    if len(objects) > 1 and any(f.get('object') not in names for f in critical):
        errors.append('name the printed object for every critical feature')
    saved = record.get('report') if isinstance(record.get('report'), dict) else {}
    try:
        path = artifact(saved.get('file'))
        report = json.loads(path.read_text()) if path and digest(path) == saved.get('sha256') else None
        folder = Path(saved['file']).parent
        if (not table or report['method'] != 'mechanics-v1' or report['record_sha256'] != signature(record)
                or set(report['artifacts']) != {'table.md', 'loads.svg'}
                or any(not artifact(str(folder/k)) or digest(artifact(str(folder/k))) != v
                       for k, v in report['artifacts'].items())):
            raise ValueError
    except (ValueError, KeyError, TypeError, OSError, AttributeError):
        errors.append('missing or stale pose comparison table and load diagram. Run python3 -m dtp mechanics report JOB')
    if stage != 'check':
        return errors, notices, table

    if binding.get('slice_sha256') != data.get('sha256') or not said(data.get('sha256')):
        errors.append('mechanics binding does not match this slice')
    placed = settings = None
    path = artifact(data.get('sliced_file', ''))
    try:
        if path and path.suffix.lower() == '.3mf':
            placed, settings = slice_objects(path, data.get('plate'))
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile, ET.ParseError):
        placed = None
    if placed is None:
        errors.append('object transforms unknown in this slice. Pose review stays pending')
    else:
        for o in objects:
            name, target = o.get('name'), by_id.get(o.get('pose', chosen))
            rows = [p for p in placed if p['name'] == name]
            if len(rows) != o.get('count', 1):
                errors.append(f"{name} expected {o.get('count', 1)} placed but the slice has {len(rows)}")
            try:
                turned = proper(o['export_rotation']) if 'export' in o else IDENTITY
            except (ValueError, KeyError):
                turned = None
            for i, p in enumerate(rows, 1):
                if p['rotation'] is None or not target or not turned:
                    errors.append(f'{name} instance {i} has an unknown transform. Pose review stays pending')
                    continue
                off = angle_between(compose(p['rotation'], turned)[2], target[2])
                if off > 1:
                    errors.append(f"{name} instance {i} is sliced {off:.0f}° away from its selected pose {o.get('pose', chosen)}")
                if p['overrides'] != (o.get('overrides') or {}):
                    errors.append(f'{name} instance {i} object process differs from the record')
        for extra in sorted({str(p['name']) for p in placed}-names):
            errors.append(f'unreviewed object on the plate — {extra}')
        if not isinstance(settings, dict):
            errors.append('slice material and process unreadable. Binding stays pending')
        elif (binding.get('material') not in (settings.get('filament_settings_id') or [])
              or binding.get('process') != settings.get('print_settings_id')):
            errors.append('bound material or process differs from the slice')
    for o in objects:
        views = o.get('previews') if isinstance(o.get('previews'), dict) else {}
        paths = o.get('paths') if isinstance(o.get('paths'), dict) else {}
        if not artifact(views.get('first_layer')) or not artifact(views.get('root')):
            errors.append(f"{o.get('name')} needs first-layer and root path previews from this slice")
        elif paths.get('status') != 'pass' or not artifact(paths.get('evidence')):
            errors.append(f"{o.get('name')} path review at roots seams walls supports and first layer is pending")
    if fit_only:
        notices.append('Passed trials show fit under the tested conditions for '+', '.join(fit_only)
                       + '. Durability needs representative loads, cycles, temperatures and time.')
    for item in record.get('exceptions') or []:
        if (isinstance(item, dict) and item.get('revision') == data.get('revision') and said(item.get('reason'))
                and str(item.get('plate')) == str(data.get('plate')) and item.get('sha256') == data.get('sha256')
                and artifact(item.get('evidence'))):
            notices.append('Exception recorded for this exact revision plate and slice — '+item['reason'].strip()
                           + '. Missing or failed evidence stays missing.')
        else:
            errors.append('recorded exception does not match this revision plate and slice')
    return errors, notices, table


def markdown(record, table):
    lines = ['# Force and print orientation comparison', '',
             '| Pose | Datum | Tilt | Feature | Failure mode | Alignment | Flag | Supports | Conflicts |',
             '|---|---|---:|---|---|---:|---|---|---|']
    for row in table['poses']:
        for i, (fid, entry) in enumerate(row['features'].items()):
            value = entry.get('alignment')
            lines.append('| %s | %s | %s | %s%s | %s | %s | %s | %s | %s |' % (
                row['pose'] if not i else '', row['datum'] if not i else '',
                f"{row.get('tilt_deg', 0):.0f}°" if not i else '', fid, ' (critical)' if entry['critical'] else '',
                entry['mode'], 'n/a' if value is None else f'{value:.2f}', entry.get('flag', 'assess separately'),
                row['support'] if not i else '', '; '.join(row['conflicts']+row['unassessed']) if not i else ''))
    selected = record.get('selected') if isinstance(record.get('selected'), dict) else {}
    lines += ['', '**Selected pose** — '+str(selected.get('pose', 'none, exploratory')),
              '**Controlling load** — '+str(selected.get('controlling_load', 'unknown')),
              '**Weakest region** — '+str(selected.get('weakest', 'unknown')),
              '**Mitigation** — '+str(selected.get('mitigation', 'pending')),
              '**Next physical check** — '+str(selected.get('next_check', record.get('experiment', 'pending'))), '']
    for pose, reason in (selected.get('rejected') or {}).items():
        lines.append(f'- Rejected {pose} — {reason}')
    lines += ['', 'Keep measurements, CAD assumptions, geometric predictions, sliced paths and physical observations distinct.',
              '', LIMITS, '']
    return '\n'.join(lines)


def diagram(record, table):
    """Schematic per pose. Layer planes are horizontal, the bar is the tensile axis, the dashed line a possible crack."""
    rows = [f for f in record['features'] if f.get('critical') is True]
    w, h = 170, 150
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{max(470, 90+w*len(table["poses"]))}" height="{104+h*max(1, len(rows))}" '
           'font-family="Arial, Helvetica, sans-serif" font-size="12" role="img">',
           '<title>Load path, layer planes and possible crack for each pose</title>',
           '<rect width="100%" height="100%" fill="#ffffff"/>']
    colour = dict(high='#c0392b', partial='#b9770e', low='#1e8449')
    for j, row in enumerate(table['poses']):
        x = 90+w*j
        out.append(f'<text x="{x+w/2}" y="20" text-anchor="middle" font-weight="bold">{row["pose"]}</text>')
        for i, f in enumerate(rows):
            y = 34+h*i
            entry = row['features'][f['id']]
            if not j:
                out.append(f'<text x="8" y="{y+h/2}">{f["id"]}</text>')
            out.append(f'<rect x="{x+6}" y="{y}" width="{w-12}" height="{h-34}" fill="#f6f8f8" stroke="#99a3a4"/>')
            for k in range(1, 8):
                out.append(f'<line x1="{x+6}" y1="{y+k*(h-34)/8:.1f}" x2="{x+w-6}" y2="{y+k*(h-34)/8:.1f}" stroke="#d5dbdb"/>')
            if 'alignment' not in entry:
                out.append(f'<text x="{x+w/2}" y="{y+h/2-12}" text-anchor="middle">{entry["mode"]}: assess separately</text>')
                continue
            a = entry['alignment']
            phi = math.asin(min(1., a))
            cx, cy, length = x+w/2-24*math.cos(phi), y+h-46, 62
            tx, ty = cx+length*math.cos(phi), cy-length*math.sin(phi)
            tone = colour[entry['flag']]
            out.append(f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="{tone}" stroke-width="7" stroke-linecap="round"/>')
            out.append(f'<line x1="{cx-26:.1f}" y1="{cy:.1f}" x2="{cx+26:.1f}" y2="{cy:.1f}" stroke="{tone}" stroke-width="2" stroke-dasharray="5 3"/>')
            px, py = tx-24*math.sin(phi), ty-24*math.cos(phi)
            out.append(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{tx-8*math.sin(phi):.1f}" y2="{ty-8*math.cos(phi):.1f}" stroke="#1b2631" stroke-width="2" marker-end="url(#tip)"/>')
            out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="4" fill="#1b2631"/>')
            out.append(f'<text x="{x+w/2}" y="{y+h-18}" text-anchor="middle" fill="{tone}">{a:.2f} {entry["flag"]}</text>')
    out.insert(3, '<defs><marker id="tip" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
                  '<path d="M0 0L6 3L0 6z" fill="#1b2631"/></marker></defs>')
    for k, line in enumerate(('Grey lines: layer planes. Bar: local tensile axis from the root dot.',
                              'Arrow: push. Dashed: layer plane a crack could follow.',
                              'Number: alignment flag for review, not strength.')):
        out.append(f'<text x="8" y="{56+h*max(1, len(rows))+16*k}">{line}</text>')
    out.append('</svg>')
    return '\n'.join(out)+'\n'


def job_path(root, name):
    if not isinstance(name, str) or not re.fullmatch(NAME, name):
        raise ValueError('Use a simple job name')
    job = root/'jobs'/name
    if job.is_symlink() or job.parent.is_symlink() or not (job/'review.json').is_file():
        raise ValueError('Expected a local job with review.json')
    return job


def functional(job):
    data = json.loads((job/'review.json').read_text())
    record = data.get('mechanics') if isinstance(data, dict) else None
    if not isinstance(record, dict) or record.get('classification') != 'functional':
        raise ValueError('Expected a functional mechanics record in review.json')
    return data, record


def write_report(root, name):
    """Save the comparison table and load diagram inside the job and bind them to the record."""
    job = job_path(root, name)
    data, record = functional(job)
    table = compare(record)
    folder = job/'mechanics'
    if folder.is_symlink():
        raise ValueError('Expected a regular job folder')
    folder.mkdir(exist_ok=True)
    (folder/'table.md').write_text(markdown(record, table))
    (folder/'loads.svg').write_text(diagram(record, table))
    report = dict(method='mechanics-v1', job=name, record_sha256=signature(record), table=table,
                  artifacts={k: digest(folder/k) for k in ('table.md', 'loads.svg')})
    (folder/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    record['report'] = dict(file='mechanics/report.json', sha256=digest(folder/'report.json'))
    (job/'review.json').write_text(json.dumps(data, indent=2)+'\n')
    return dict(job=name, table='mechanics/table.md', diagram='mechanics/loads.svg',
                conflict_free=table['conflict_free'], limits=LIMITS)


def record_failure(root, name, feature, facts, hypotheses=()):
    """Record an observed failure, hold this revision and remember it for related designs."""
    job = job_path(root, name)
    data, record = functional(job)
    item = next((f for f in record.get('features') or [] if isinstance(f, dict) and f.get('id') == feature), None)
    facts, hypotheses = list(facts), list(hypotheses)
    if not item or not facts or not all(isinstance(s, str) and s.strip() for s in facts+hypotheses):
        raise ValueError('Name a recorded feature and at least one observed fact')
    selected = record.get('selected') if isinstance(record.get('selected'), dict) else {}
    objects = [o for o in record.get('objects') or [] if isinstance(o, dict)]
    placed = next((o for o in objects if o.get('name') == item.get('object')), objects[0] if objects else {})
    pose = placed.get('pose', selected.get('pose'))
    share = None
    try:
        matrix = next(pose_matrix(p)[0] for p in record.get('poses') or [] if p.get('id') == pose)
        share = round(alignment(matrix, item['failure']['tensile_axis']), 4)
    except (StopIteration, KeyError, TypeError, ValueError):
        pass
    binding = record.get('binding') if isinstance(record.get('binding'), dict) else {}
    folder = job/'mechanics'
    if folder.is_symlink():
        raise ValueError('Expected a regular job folder')
    folder.mkdir(exist_ok=True)
    count = 1+sum(1 for _ in folder.glob('failure-*.md'))
    note = folder/f'failure-{count}.md'
    note.write_text('\n'.join([f'# Failure at {feature}', '', '## Observed', *('- '+s.strip() for s in facts), '',
                               '## Possible causes, unverified', *('- '+s.strip() for s in hypotheses), '']))
    section = item.get('section') if isinstance(item.get('section'), dict) else {}
    motion = item.get('motion') if isinstance(item.get('motion'), dict) else {}
    spans = [motion.get(k) for k in ('opening_mm', 'hook_span_mm')]
    travel = round(max(0., (spans[1]-spans[0])/motion.get('sides', 2)), 4) if all(num(x, 1e-6) for x in spans) and motion.get('sides', 2) in (1, 2) else None
    row = history(root, dict(kind=item.get('kind') or 'other', mode=(item.get('failure') or {}).get('mode'), alignment=share,
                             strain=strain(section, travel), travel_mm=travel, section={k: section.get(k) for k in SECTION},
                             material=binding.get('material'), process=binding.get('process'),
                             facts=facts, hypotheses=hypotheses, source=name))[-1]
    record.setdefault('physical', []).append(dict(
        id=f'failure-{row["id"]}', feature=feature, loads=[], result='failed', observation=f'mechanics/{note.name}',
        sha256=digest(note), alignment=share, material=binding.get('material'), process=binding.get('process'),
        facts=facts, hypotheses=hypotheses))
    plan = data.get('fit_plan') if isinstance(data.get('fit_plan'), dict) else {}
    for interface in plan.get('interfaces') or []:
        if isinstance(interface, dict) and interface.get('name') == item.get('interface'):
            interface['result'] = 'failed'
            if isinstance(interface.get('snap'), dict):
                interface['snap']['trial'] = 'failed'
    for key in ('fit', 'manufacturing'):
        if isinstance(data.get('checks', {}).get(key), dict):
            data['checks'][key]['status'] = 'fail'
    data.setdefault('approvals_invalidated', []).append(f'{feature} failed a physical trial (failure {row["id"]})')
    (job/'review.json').write_text(json.dumps(data, indent=2)+'\n')
    return dict(job=name, failure=row['id'], kind=row['kind'], strain=row['strain'], observation=f'mechanics/{note.name}',
                next='Any later feature of this type under similar alignment and strain must compare against it. '
                     'Causes stay hypotheses until tested.')


def study(record, rotations):
    """Alignment for geometric study candidates plus tilted poses that need supports. Analysis only."""
    features = [f for f in record.get('features') or [] if isinstance(f, dict) and f.get('critical') is True]
    extra = {f'tilt 45° about {name}': rotation(axis, 45) for name, axis in (('X', [1, 0, 0]), ('Y', [0, 1, 0]))}
    rows = {}
    for label, matrix in {**rotations, **extra}.items():
        entry = dict(features={}, conflicts=[], exported=label in rotations, needs_support=label in extra)
        for f in features:
            failure = f.get('failure') if isinstance(f.get('failure'), dict) else {}
            try:
                share = alignment(matrix, failure['tensile_axis'])
            except (KeyError, ValueError):
                entry['conflicts'].append(f"{f.get('id')} tensile axis unknown")
                continue
            entry['features'][f.get('id')] = dict(alignment=round(share, 4), flag=band(share))
            if band(share) == 'high':
                entry['conflicts'].append(f"{f.get('id')} tension crosses layers ({share:.2f})")
        rows[label] = entry
    return dict(candidates=rows, limits=LIMITS)


def hints(topics):
    """Turn planning advice for loaded parts into the evidence the gates will ask for."""
    loaded = sorted(set(topics) & {'load', 'flex', 'fit', 'stand'})
    return dict(function_hint='functional' if loaded else 'unclassified', matched_topics=loaded, record='mechanics in review.json',
                guide=GUIDE, preflight='python3 workflow.py preflight JOB',
                evidence=['whether the feature is needed at all, against a simpler mechanism, standard hardware and another assembly order',
                          'function, contact, restraint, motion, assembly and environment',
                          'what locates, carries, moves and retains, and whether one feature must do conflicting jobs',
                          'each load with region, restraint, direction, magnitude, source and consequence',
                          'likely fracture, local tensile axis and the interface that could open or shear',
                          'current, tilted and side poses with a reason for every rejection',
                          'a provisional pose or an exploratory status with the experiment needed',
                          'travel at the contact point and at the free tip, from first contact through release',
                          'trials that match the claim: fit as tested, durability only with cycles, time and temperature'],
                note='A keyword hint is not a classification. Unknown function stays pending. '
                     'A decorative part needs only a short exemption.')


def main(argv=None):
    from .paths import ROOT
    parser = argparse.ArgumentParser(prog='python3 -m dtp mechanics', description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('preflight', 'poses'):
        commands.add_parser(name, help='Read a mechanics record or review from a JSON file').add_argument('file', type=Path)
    snap = commands.add_parser('snap', help='Inward travel per side from opening and hook span in mm')
    snap.add_argument('opening', type=float)
    snap.add_argument('span', type=float)
    for name in ('seated', 'clearance', 'contact', 'tip', 'tip-clearance'):
        snap.add_argument('--'+name, type=float)
    snap.add_argument('--sides', type=int, default=2)
    commands.add_parser('report', help='Save the comparison table and load diagram in a job').add_argument('job')
    fail = commands.add_parser('fail', help='Record an observed failure and hold the revision')
    fail.add_argument('job')
    fail.add_argument('feature')
    fail.add_argument('--fact', action='append', required=True, help='What was observed')
    fail.add_argument('--hypothesis', action='append', default=[], help='A possible cause, unverified')
    commands.add_parser('failures', help='List the private failure history').add_argument('--kind', choices=KINDS)
    args = parser.parse_args(argv)
    code = 0
    try:
        if args.action in ('preflight', 'poses'):
            data = json.loads(args.file.read_text())
            if not isinstance(data, dict):
                raise ValueError('Expected a JSON object')
            if 'mechanics' not in data:
                data = dict(schema=3, mechanics=data)
            if args.action == 'poses':
                result = compare(data['mechanics'])
            else:
                errors, notices, table = review(data, lambda name: None, 'preflight', ROOT)
                result = dict(stage='preflight', complete=not errors, errors=errors, notices=notices,
                              table=table, print_ready=False)
                code = int(bool(errors))
        elif args.action == 'snap':
            result = snap_motion(args.opening, args.span, args.seated, args.clearance, args.sides,
                                 args.contact, args.tip, args.tip_clearance)
        elif args.action == 'report':
            result = write_report(ROOT, args.job)
        elif args.action == 'fail':
            result = record_failure(ROOT, args.job, args.feature, args.fact, args.hypothesis)
        else:
            result = history(ROOT, kind=args.kind)
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error) as exc:
        parser.error(str(exc) or 'Check the mechanics record')
    print(json.dumps(result, indent=2))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
