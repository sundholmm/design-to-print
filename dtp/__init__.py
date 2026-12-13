"""Design-to-print utilities for Python 3.12 and newer."""
import sys

if sys.version_info < (3, 12):
    raise SystemExit('Use Python 3.12 or newer for design-to-print.')
