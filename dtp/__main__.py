"""Offline utilities, run from the checkout with python3 -m dtp."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from . import demo

from .cad import compare
from .mesh import inspect
from .local import doctor, history, setup

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('setup', 'doctor', 'history'):
        commands.add_parser(name)
    example = commands.add_parser('demo', help='Create a fresh private demonstration job')
    example.add_argument('name', nargs='?', choices=demo.NAMES, default='organizer')
    example.add_argument('--rebuild', action='store_true', help='Rebuild native CAD with SolidCraft on macOS')
    record = commands.add_parser('record')
    for field in ('job', 'feature', 'orientation'):
        record.add_argument(field)
    for field in ('nominal', 'measured'):
        record.add_argument(field, type=float)
    mesh = commands.add_parser('mesh', help='Compare one binary STL to CAD in mm')
    mesh.add_argument('file', type=Path)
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
        if args.action == 'demo':
            result = demo.run(ROOT, args.name, demo.SOLIDCRAFT if args.rebuild else None)
            print(json.dumps(result, indent=2))
            return int(not result['mesh_pass'])
        if args.action == 'setup':
            setup(ROOT)
            print('Private directories and profile available. Run python3 -m dtp doctor.')
            return
        if args.action == 'mesh':
            result = inspect(args.file.read_bytes(), args.size, args.tolerance,
                             args.volume, args.volume_tolerance)
            print(json.dumps(result, indent=2))
            return int(bool(result['errors']))
        if args.action == 'trial':
            result = compare(json.loads(args.file.read_text()), args.body, args.axis,
                             args.nominal, args.varied, args.tolerance)
        elif args.action == 'doctor':
            result = doctor(ROOT)
        elif args.action == 'record':
            if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', args.job):
                parser.error('Use a simple job name')
            result = history(ROOT, (args.job, args.feature, args.orientation, args.nominal, args.measured))[0]
        else:
            result = history(ROOT)
        print(json.dumps(result, indent=2))
    except subprocess.SubprocessError:
        parser.error('External command failed. Check installation and the last saved stage.')
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    raise SystemExit(main())
