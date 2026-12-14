"""Compare normalized, offline profile observations. Never read connection settings."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

from .local import FIELDS, context, missing
from .paths import ROOT
from .integrations import CATALOG

KEYS = dict(printer='printer_model',machine_preset='printer_settings_id',nozzle_mm='nozzle_diameter',
            plate='curr_bed_type',filament_preset='filament_settings_id',process_preset='print_settings_id')


def effective(settings):
    row = {}
    for key,field in KEYS.items():
        value = settings.get(field)
        if isinstance(value,list):
            value = value[0] if len(value)==1 else None
        if key=='nozzle_mm':
            try:
                value = float(value)
            except (TypeError,ValueError):
                value = None
        if key=='printer' and isinstance(value,str):
            value = value.removeprefix('Bambu Lab ')
        row[key] = value
    return row



def machine_evidence(settings):
    # A direct CLI import can retain the P2S name but silently use generic defaults.
    keys = ('printable_area','machine_start_gcode','machine_end_gcode')
    return {k:sha256(json.dumps(settings[k],sort_keys=True).encode()).hexdigest()
            for k in keys if settings.get(k)}


def discover(profile,catalog=CATALOG):
    """Resolve named system presets and inherited compatibility without loading user settings."""
    result = {k:[] for k in FIELDS}
    if not catalog.is_file():
        return result
    index = json.loads(catalog.read_text())
    folder = catalog.with_suffix('').resolve()
    result['catalog_version'] = index['version']
    for family in ('machine','filament','process'):
        field = family+'_preset'
        target = profile.get(field)
        records = {}
        for record in index[family+'_list']:
            records.setdefault(record['name'],[]).append(record['sub_path'])
        resolved = {}

        def resolve(name, stack=()):
            if name in resolved:
                return resolved[name]
            locations = records.get(name,[])
            if len(locations)!=1 or name in stack or len(stack)>=64:
                raise ValueError('Missing, ambiguous or cyclic system preset')
            path = (folder/locations[0]).resolve()
            if not path.is_relative_to(folder) or not path.is_file():
                raise ValueError('Invalid preset location')
            row = json.loads(path.read_text())
            if row.get('name')!=name:
                raise ValueError('Preset name mismatch')
            parents = ([row['inherits']] if row.get('inherits') else []) + row.get('include',[])
            values = {}
            for parent in parents:
                values.update(resolve(parent, stack+(name,)))
            resolved[name] = values | row
            return resolved[name]

        try:
            values = resolve(target)
        except (ValueError,TypeError):
            continue
        if not target or values.get('instantiation')!='true':
            continue
        if family=='machine':
            info = effective(values)
            result['machine_evidence'] = machine_evidence(values)
            for key in ('printer','nozzle_mm'):
                result[key] = [info[key]]
        elif profile.get('machine_preset') not in values.get('compatible_printers',[]):
            continue
        result[field] = [target]
    # The physical bed choice must come from a separate observation.
    return result


def compare(saved,installed,**sources):
    rows = {}
    for key in FIELDS:
        values = {name:row.get(key) for name,row in dict(saved=saved,**sources).items()}
        choices = installed.get(key)
        count = choices.count(values['saved']) if isinstance(choices,list) else 0
        problems = [k+' missing' for k,v in values.items() if missing({key:v})]
        if count != 1:
            problems.append('ambiguous preset' if count else 'unconfirmed installed value')
        for k,v in values.items():
            if v!=values['saved']:
                problems.append(k+' differs')
        rows[key] = dict(values=values,installed_matches=count,problems=problems)
    return dict(fields=rows,matched=all(not r['problems'] for r in rows.values()),live_readiness='unknown')


def check_project(settings):
    """Require a support-free Studio project that matches the saved profile and installed presets."""
    profile = context(ROOT)
    if gaps := missing(profile):
        raise ValueError('Missing profile fields: '+', '.join(gaps))
    installed = discover(profile)
    # This is the selected plate for offline slicing. Actual installation is unobserved.
    installed.update(plate=[profile['plate']],plate_source='saved profile, physical check pending')
    match = compare(profile,installed,project=effective(settings))
    if not match['matched']:
        raise ValueError('Studio project, installed presets and saved profile must match')
    expected = installed.get('machine_evidence',{})
    if len(expected)!=3 or machine_evidence(settings)!=expected:
        raise ValueError('Bed dimensions or machine start/end code differ from installed preset')
    if settings.get('wall_generator') not in ('classic','arachne'):
        raise ValueError('Unsupported wall generator')
    if settings.get('enable_support') not in ('0',False):
        raise ValueError('Use a support-free project')
    return profile,installed


def sync(root,settings,installed,apply=False):
    path = root/'local/profile.json'
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Use a regular local profile')
    original = path.read_bytes()
    proposed = effective(settings)
    report = compare(context(root),installed,proposed=proposed)
    report['changed'] = False
    if not apply or report['matched']:
        return report
    if not compare(proposed,installed)['matched']:
        raise ValueError('Incomplete or ambiguous candidate. Check installed presets.')
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='profile-backup-',delete=False) as backup:
        backup.write(original)
    with tempfile.NamedTemporaryFile(dir=path.parent,mode='w',delete=False) as updated:
        json.dump(json.loads(original)|proposed,updated,indent=2,allow_nan=False)
    if path.read_bytes()!=original:
        raise ValueError('Profile changed during review')
    os.replace(updated.name,path)
    return dict(changed=True,backup=Path(backup.name).name,previous=report)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('settings',type=Path,nargs='?')
    parser.add_argument('installed',type=Path,nargs='?')
    parser.add_argument('--apply',action='store_true')
    args = parser.parse_args()
    try:
        if args.settings is None and not args.apply:
            print(json.dumps(discover(context(ROOT)),indent=2))
        elif args.settings is None or args.installed is None:
            parser.error('Supply settings and installed evidence together')
        else:
            print(json.dumps(sync(ROOT,json.loads(args.settings.read_text()),
                                  json.loads(args.installed.read_text()),args.apply),indent=2))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
