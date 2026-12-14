"""Resolve the private job root from either entry point."""
import json
from pathlib import Path

SYSTEM = Path(__file__).resolve().parents[1]
INSTALLED = SYSTEM.name == 'system' and (SYSTEM / '.release.json').is_file()
ROOT = SYSTEM.parent if INSTALLED else SYSTEM


def find_jobs(query, workspace=None):
    """Read names only. Never redirect writes or choose between duplicate names."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError('Provide a nonempty job name fragment')
    daily = workspace or (ROOT if INSTALLED else Path.home()/'DesignToPrint')
    matches = []
    for root in dict.fromkeys((daily, ROOT)):
        jobs = root/'jobs'
        if root.is_symlink() or jobs.is_symlink() or not jobs.is_dir():
            continue
        for job in sorted(jobs.iterdir()):
            if (query.casefold() in job.name.casefold() and not job.is_symlink()
                    and job.is_dir() and (job/'review.json').is_file()):
                matches.append(str(job))
    return matches


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')
