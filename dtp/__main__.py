"""Offline utilities, run from the checkout with python3 -m dtp."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from . import onboard, quality, drying

from .cad import compare
from .mesh import inspect, checked
from .local import DIRECTIONS, FEATURES, doctor, history, setup

from .paths import ROOT, find_jobs


def main():
    import sys
    if sys.argv[1:2] == ['mechanics']:
        from . import mechanics
        return mechanics.main(sys.argv[2:])
    if sys.argv[1:2] == ['lessons']:
        from . import lessons
        return lessons.main(sys.argv[2:])
    if sys.argv[1:2] == ['sheet']:
        from . import sheet
        return sheet.main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('setup', 'history', 'setup-printer', 'setup-lan', 'wizard'):
        commands.add_parser(name)
    commands.add_parser('drying', help='Offline AMS 2 Pro snapshot').add_argument('file',type=Path)
    advice = commands.add_parser('quality', help='Plan finish, function and print checks offline')
    advice.add_argument('brief')
    advice.add_argument('--topic', choices=list(quality.EXTRA), action='append')
    rank = commands.add_parser('rank', help='Compare reviewer observations in a JSON file')
    rank.add_argument('file', type=Path)
    commands.add_parser('mechanics', help='Force and print orientation review. See python3 -m dtp mechanics --help')
    commands.add_parser('lessons', help='What earlier prints taught. See python3 -m dtp lessons --help')
    commands.add_parser('sheet', help='Check sheet metal against a supplier. See python3 -m dtp sheet --help')
    lookup = commands.add_parser('find-job', help='Find job names in daily and development workspaces')
    lookup.add_argument('query')
    lookup.add_argument('--workspace', type=Path)
    diagnostics = commands.add_parser('doctor')
    diagnostics.add_argument('--solidcraft-port', type=int, help='Check a live local SolidCraft app')
    config = commands.add_parser('configure')
    config.add_argument('client', choices=onboard.CLIENTS)
    config.add_argument('server', choices=onboard.SERVERS)
    config.add_argument('--solidcraft-port', type=int)
    config.add_argument('--apply', action='store_true', help='Add only a missing entry')
    record = commands.add_parser('record')
    record.add_argument('--conditions',type=json.loads,help='JSON with material_lot, conditioning and process')
    record.add_argument('job')
    record.add_argument('feature', choices=FEATURES)
    record.add_argument('orientation', choices=DIRECTIONS, help='direction of the measured size relative to the layers')
    for field in ('nominal', 'measured'):
        record.add_argument(field, type=float)
    mesh = commands.add_parser('mesh', help='Compare one binary STL to CAD in mm')
    mesh.add_argument('file', type=Path)
    mesh.add_argument('--intersections', action='store_true')
    mesh.add_argument('--size', type=float, nargs=3, required=True, metavar=('X', 'Y', 'Z'))
    mesh.add_argument('--tolerance', type=float, required=True, help='absolute mm per axis')
    mesh.add_argument('--volume', type=float, required=True, help='CAD cubic mm')
    mesh.add_argument('--volume-tolerance', type=float, required=True, help='absolute cubic mm')
    cad = commands.add_parser('trial', help='Check a reversible SolidCraft extent trial')
    cad.add_argument('file', type=Path)
    cad.add_argument('body')
    cad.add_argument('axis', choices=list('xyz'))
    cad.add_argument('nominal', type=float)
    cad.add_argument('varied', type=float)
    cad.add_argument('--tolerance', type=float, required=True)
    args = parser.parse_args()
    try:
        if args.action == 'find-job':
            print(json.dumps(find_jobs(args.query,args.workspace),indent=2))
            return
        if args.action == 'configure':
            return onboard.configure(ROOT, args.client, args.server, args.solidcraft_port, args.apply)
        if args.action in ('setup-printer', 'setup-lan', 'wizard'):
            setup(ROOT)
            return {'setup-printer': onboard.printer, 'setup-lan': onboard.connection,
                    'wizard': onboard.wizard}[args.action](ROOT)
        if args.action == 'setup':
            setup(ROOT)
            print('Private directories and profile available. Run python3 -m dtp doctor.')
            return
        if args.action == 'mesh':
            data = args.file.read_bytes()
            result = inspect(data, args.size, args.tolerance,
                             args.volume, args.volume_tolerance)
            if args.intersections:
                contacts = checked(data)
                result.update(intersections=contacts['intersections'],unchecked=contacts['unchecked'],
                              volume_reliable=contacts['volume_reliable'])
                result['errors'].extend(k for k in contacts['errors'] if k not in result['errors'])
            print(json.dumps(result, indent=2))
            return int(bool(result['errors']))
        if args.action == 'drying':
            result = drying.plan(**json.loads(args.file.read_text()))
        elif args.action == 'quality':
            result = quality.plan(args.brief, args.topic)
        elif args.action == 'rank':
            data = json.loads(args.file.read_text())
            if not isinstance(data, dict) or set(data) != {'required', 'priorities', 'candidates'}:
                parser.error('Expected required, priorities and candidates')
            result = quality.compare(**data)
        elif args.action == 'trial':
            result = compare(json.loads(args.file.read_text()), args.body, args.axis,
                             args.nominal, args.varied, args.tolerance)
        elif args.action == 'doctor':
            result = doctor(ROOT) | onboard.diagnostics(ROOT)
            if args.solidcraft_port is not None:
                result['solidcraft_live'] = onboard.probe(args.solidcraft_port)
        elif args.action == 'record':
            if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', args.job):
                parser.error('Use a simple job name')
            result = history(ROOT, (args.job, args.feature, args.orientation, args.nominal, args.measured),conditions=args.conditions)[0]
        else:
            result = history(ROOT)
        print(json.dumps(result, indent=2))
    except (KeyboardInterrupt, EOFError):
        parser.error('Setup cancelled')
    except subprocess.SubprocessError:
        parser.error('External command failed. Check installation and the last saved stage.')
    except (OSError, TypeError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
