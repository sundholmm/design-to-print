"""Private configuration and observations. No discovery over the network."""
import json
import math
import os
from pathlib import Path
import plistlib
import shutil
import sqlite3
import subprocess
import re
import sys
from contextlib import closing

from .integrations import CAD, STUDIO, CATALOG

FIELDS = ('printer', 'machine_preset', 'nozzle_mm', 'plate', 'filament_preset', 'process_preset')


def setup(root):
    for name in ('local', 'jobs'):
        folder = root / name
        if folder.is_symlink():
            raise ValueError('Private directory must be local')
        folder.mkdir(mode=0o700, exist_ok=True)
    profile = root / 'local/profile.json'
    if not profile.exists():
        with profile.open('xb') as stream:
            stream.write((root / 'profile.example.json').read_bytes())


def positive(value):
    return type(value) in (float, int) and math.isfinite(value) and value > 0


def context(root):
    data = json.loads((root / 'local/profile.json').read_text())
    if not isinstance(data, dict):
        raise ValueError('Expected a profile object')
    return {key: data.get(key) for key in FIELDS}


def missing(profile):
    return [k for k, v in profile.items() if not (
        positive(v) if k == 'nozzle_mm' else isinstance(v, str) and v.strip())]


def camera_ffmpeg(banner):
    """Bambu MCP passes -tls_verify to the RTSP reader, which FFmpeg accepts from 8.0."""
    found = re.match(rb'ffmpeg version n?([0-9]+)[.]([0-9]+)', banner or b'')
    if banner is None:
        return None, 'missing — X1, P2S, H2 and X2D cameras need FFmpeg 8.0 or newer'
    if not found:
        return None, 'unrecognised version — X1, P2S, H2 and X2D cameras need FFmpeg 8.0 or newer'
    version = '%d.%d' % (int(found[1]), int(found[2]))
    if int(found[1]) < 8:
        return version, 'too old — X1, P2S, H2 and X2D cameras need FFmpeg 8.0 or newer'
    return version, 'ok'


def doctor(root):
    from .studio import export_status
    result = {'studio_export': export_status(), 'python': sys.version.split()[0], 'sqlite': sqlite3.sqlite_version,
              'mcp': 'requires live Codex checks'}
    for binary in ('git', 'node', 'npx'):
        result[binary] = bool(shutil.which(binary))
    result['node_version'] = None
    if result['node']:
        try:
            version = subprocess.run(['node', '--version'], capture_output=True,
                                     timeout=3, check=True).stdout.strip()
            if re.fullmatch(rb'v[0-9]+[.][0-9]+[.][0-9]+', version):
                result['node_version'] = version.decode('ascii')
        except (OSError, subprocess.SubprocessError):
            pass
    banner = None
    try:
        banner = subprocess.run(['ffmpeg', '-version'], capture_output=True,
                                timeout=3, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        pass
    result['ffmpeg_version'], result['camera_ffmpeg'] = camera_ffmpeg(banner)
    for app, binary in [('SolidCraft', CAD), ('BambuStudio', STUDIO)]:
        contents = binary.parent.parent
        result[app] = binary.is_file() and os.access(binary, os.X_OK)
        try:
            with (contents / 'Info.plist').open('rb') as stream:
                result[app + '_version'] = plistlib.load(stream).get('CFBundleShortVersionString')
        except (OSError, plistlib.InvalidFileException, ValueError):
            result[app + '_version'] = None
    try:
        profile = context(root)
        result['missing_fields'] = missing(profile)
        directory = CATALOG.parent / 'BBL/machine'
        result['bundled_machine_match'] = False
        for path in directory.glob('*.json'):
            if path.stem != profile['machine_preset']:
                continue
            preset = json.loads(path.read_text())
            result['bundled_machine_match'] = (
                preset.get('name') == path.stem and
                preset.get('printer_model') in (profile['printer'], 'Bambu Lab ' + str(profile['printer'])) and
                str(profile['nozzle_mm']) in preset.get('nozzle_diameter', []))
    except (OSError, ValueError, AttributeError, TypeError):
        result['profile_error'] = 'Missing or invalid profile or machine definition'
    return result


def trial_context(values):
    keys = {'material_lot','conditioning','process'}
    if values is None:
        return None
    if (not isinstance(values,dict) or set(values)!=keys or
            any(not isinstance(v,str) or not v.strip() or v.strip().lower() in ('unknown','pending','?')
                for v in values.values())):
        raise ValueError('Specify material_lot, conditioning and effective process for the trial')
    return json.dumps({k:v.strip() for k,v in values.items()},sort_keys=True)


# What was measured and how it lies relative to the layers. Fixed lists keep one part's results usable by the next.
FEATURES = ('hole', 'shaft', 'slot', 'tab', 'wall', 'outer', 'gap')
DIRECTIONS = ('in_plane', 'across_layers', 'tilted')


def history(root, observation=None, *, conditions=None):
    db = root / 'local/calibration.sqlite3'
    if observation is None and not db.exists():
        return []
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY, recorded TEXT DEFAULT CURRENT_TIMESTAMP,
            profile TEXT NOT NULL, job TEXT NOT NULL, feature TEXT NOT NULL, orientation TEXT NOT NULL,
            nominal REAL NOT NULL, measured REAL NOT NULL, conditions TEXT)""")
        if observation is not None:
            job, feature, orientation, nominal, measured = observation
            profile = context(root)
            if missing(profile) or not all(map(positive, (nominal, measured))):
                raise ValueError('Complete the profile and supply positive finite dimensions')
            if feature not in FEATURES or orientation not in DIRECTIONS or not (root / 'jobs' / job / 'review.json').is_file():
                raise ValueError('Expected a job, a feature from '+' '.join(FEATURES)+' and a direction from '+' '.join(DIRECTIONS))
            conn.execute('INSERT INTO measurements(profile,job,feature,orientation,nominal,measured,conditions) VALUES(?,?,?,?,?,?,?)',
                         (json.dumps(profile), job, feature, orientation, nominal, measured, trial_context(conditions)))
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            'SELECT *, measured - nominal AS deviation_mm FROM measurements ORDER BY id DESC')]
