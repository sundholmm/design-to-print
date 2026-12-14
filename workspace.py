"""Install a tracked software snapshot without a Git checkout or personal data."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

SOURCE = Path(__file__).resolve().parent
# Stable entry points. Client-specific settings beside the skill directories stay private.
ENTRIES = ('dtp', 'docs', '.agents/skills', '.claude/skills',
           'workflow.py', 'client_bridge.py', 'install.sh', 'requirements-preview.txt',
           'profile.example.json', 'AGENTS.md', 'CLAUDE.md', 'README.md', 'QUICKSTART.md', 'ROADMAP.md', 'LICENSE')
MARKER = '.release.json'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=SOURCE)


def inventory(directory):
    files = {}
    for path in directory.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'Unexpected symlink in software: {path.name}')
        if path.is_dir() or path == directory / MARKER:
            continue
        if path.parent.name == '__pycache__' and path.suffix == '.pyc':
            continue
        if not path.is_file():
            raise ValueError('Unexpected special file in software')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        files[path.relative_to(directory).as_posix()] = [digest, bool(path.stat().st_mode & 0o111)]
    return files


def verify(directory):
    marker = directory / MARKER
    if directory.is_symlink() or marker.is_symlink() or not marker.is_file():
        raise ValueError('Missing or unsafe installation manifest')
    saved = json.loads(marker.read_text())
    actual = inventory(directory)
    expected = saved['files']
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    if changed:
        raise ValueError('Managed files changed. Preserve and reconcile before updating: ' + ', '.join(changed))
    return saved


def stage(directory, update, local):
    ref = 'HEAD'
    if update and not local:
        git('fetch', '--no-tags', 'origin', 'main')
        ref = 'FETCH_HEAD'
    revision = git('rev-parse', '--verify', ref + '^{commit}').decode().strip()
    if local:
        paths = git('ls-files', '-z', '--', *ENTRIES)
    else:
        paths = git('ls-tree', '-rz', '--name-only', revision, '--', *ENTRIES)
    for name in paths.decode().split('\0'):
        if not name:
            continue
        relative = Path(name)
        if relative.is_absolute() or {'..', '.git'} & set(relative.parts):
            raise ValueError('Invalid source path')
        target = directory / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if local:
            source = SOURCE / relative
            if source.resolve() != source or not source.is_file():
                raise ValueError(f'Expected a regular tracked file: {name}')
            target.write_bytes(source.read_bytes())
        else:
            target.write_bytes(git('cat-file', 'blob', f'{revision}:{name}'))
    for entry in (*ENTRIES, 'dtp/paths.py'):
        if not (directory / entry).exists():
            raise ValueError(f'Incompatible release, missing {entry}')
    (directory / 'install.sh').chmod(0o700)
    saved = dict(commit=revision, local=local, files=inventory(directory))
    (directory / MARKER).write_text(json.dumps(saved, indent=2) + '\n')
    # Exercise the staged code in isolation, before touching an existing release.
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp)
        shutil.copytree(directory, probe / 'system')
        links(probe, sync=True)
        subprocess.run([sys.executable, '-B', 'workflow.py', 'init', 'smoke'],
                       cwd=probe, stdout=subprocess.DEVNULL, check=True, timeout=60)
        if not (probe / 'jobs/smoke/review.json').is_file():
            raise ValueError('Staged software failed the workspace smoke test')
    return saved


def validate_root(path):
    if path.is_symlink():
        raise ValueError('Choose a directory, not a workspace symlink')
    root = path.resolve()
    if any((p / '.git').exists() for p in (root, *root.parents)):
        raise ValueError('Choose a workspace outside all Git checkouts')
    return root


def links(root, release=None, sync=False):
    """Check the entry points of a release, by default the installed one. A release may add or drop entries.

    With sync, link what the installed release ships and unlink what it no longer has.
    Anything else found in the place of an entry stops the operation."""
    system = root / 'system'
    for entry in ENTRIES:
        path = root / entry
        if path.parent.is_symlink():
            raise ValueError(f'Unsafe workspace directory: {path.parent.name}')
        expected = os.path.relpath(system / entry, path.parent)
        linked = path.is_symlink() and os.readlink(path) == expected
        if not (release or system).joinpath(entry).exists():
            if linked and sync:
                path.unlink()
        elif not linked:
            # Only an entry that a newer release brings may be absent, and only until that release is installed.
            if path.is_symlink() or path.exists() or not (sync or release):
                raise ValueError(f'Changed workspace entry: {entry}')
            if sync:
                path.parent.mkdir(exist_ok=True)
                path.symlink_to(expected)


def install(path, update=False, local=False, rollback=False):
    root = validate_root(path)
    system = root / 'system'
    backups = root / 'backups'
    if not root.exists() and (update or rollback):
        raise ValueError('Install the workspace before updating')
    if root.exists() and not system.exists() and any(p.name != '.install.lock' for p in root.iterdir()):
        raise ValueError('Refusing to overwrite an unrecognized workspace')
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(os.open(root / '.install.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = None
        if system.exists():
            current = verify(system)
            links(root)
            if any((root / p).is_symlink() or not (root / p).is_dir() for p in ('local', 'jobs', 'backups')):
                raise ValueError('Expected real local, jobs and backups directories')
            if not (update or rollback):
                print('Already installed. Use --update to replace managed software.')
                return
        elif update or rollback or any(p.name != '.install.lock' for p in root.iterdir()):
            raise ValueError('Refusing to overwrite an unrecognized workspace')
        with tempfile.TemporaryDirectory(dir=root, prefix='.staging-') as tmp:
            candidate = Path(tmp) / 'candidate'
            if rollback:
                versions = sorted(p for p in backups.iterdir() if p.name.isdigit())
                if not versions:
                    raise ValueError('No previous installation to restore')
                previous = versions[-1]
                saved = verify(previous)
                shutil.copytree(previous, candidate)
            else:
                candidate.mkdir()
                saved = stage(candidate, update, local)
            if current and saved['files'] == current['files']:
                print('Installed software already matches this snapshot.')
                return
            if current:
                # Refuse before the swap if an entry this release adds would replace a private file.
                links(root, candidate)
                if verify(system) != current:
                    raise ValueError('Software changed during installation')
                backup = backups / str(time.time_ns())
                system.rename(backup)
                try:
                    candidate.rename(system)
                except BaseException:
                    backup.rename(system)
                    raise
                links(root, sync=True)
                print('Previous software saved in', backup)
            else:
                for folder in ('jobs', 'local', 'backups'):
                    (root / folder).mkdir(mode=0o700)
                candidate.rename(system)
                links(root, sync=True)
                shutil.copyfile(system / 'profile.example.json', root / 'local/profile.json')
            label = saved['commit'][:12] + (' (working tree)' if saved['local'] else '')
            print(f'Installed {label} in {root}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=Path.home() / 'DesignToPrint')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--update', action='store_true', help='Fetch origin/main and update managed software')
    mode.add_argument('--rollback', action='store_true', help='Restore the previous managed snapshot')
    parser.add_argument('--from-local', action='store_true', help='Use tracked working files, including edits')
    parser.add_argument('--offline', action='store_true', help='Skip interactive setup')
    args = parser.parse_args()
    if args.offline and args.update and not args.from_local:
        parser.error('An offline update requires --from-local')
    if args.rollback and args.from_local:
        parser.error('Rollback takes no source')
    try:
        os.umask(0o077)
        path = args.workspace.expanduser()
        install(path, args.update, args.from_local, args.rollback)
        if not (args.offline or args.update or args.rollback) and sys.stdin.isatty():
            subprocess.run([sys.executable, '-m', 'dtp', 'wizard'], cwd=path, check=True)
            subprocess.run([sys.executable, '-m', 'dtp', 'doctor'], cwd=path, check=True)
        print(f'Open {path} in your client. Restart any running MCP servers after updates.')
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
