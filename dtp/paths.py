"""Resolve the private job root from either entry point."""
from pathlib import Path

SYSTEM = Path(__file__).resolve().parents[1]
INSTALLED = SYSTEM.name == 'system' and (SYSTEM / '.release.json').is_file()
ROOT = SYSTEM.parent if INSTALLED else SYSTEM
