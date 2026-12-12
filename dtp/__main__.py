"""Offline utilities, run from the checkout with python3 -m dtp."""
import argparse
import json
from pathlib import Path
import re
import sqlite3

from .local import doctor, history, setup

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('setup', 'doctor', 'history'):
        commands.add_parser(name)
    record = commands.add_parser('record')
    for field in ('job', 'feature', 'orientation'):
        record.add_argument(field)
    for field in ('nominal', 'measured'):
        record.add_argument(field, type=float)
    args = parser.parse_args()
    try:
        if args.action == 'setup':
            setup(ROOT)
            print('Private directories and profile available. Run python3 -m dtp doctor.')
            return
        if args.action == 'doctor':
            result = doctor(ROOT)
        elif args.action == 'record':
            if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*', args.job):
                parser.error('Use a simple job name')
            result = history(ROOT, (args.job, args.feature, args.orientation, args.nominal, args.measured))[0]
        else:
            result = history(ROOT)
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
