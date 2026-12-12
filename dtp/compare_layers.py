"""Rank matched process experiments from two or more local layer reports."""
import argparse
import json
from pathlib import Path

from .layers import compare


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reports',nargs='+',type=Path)
    try:
        print(json.dumps(compare(parser.parse_args().reports),indent=2))
    except (ValueError,OSError,KeyError,TypeError) as exc:
        parser.error(str(exc))
