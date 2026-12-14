from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import workspace as ws


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.target = self.root / 'Daily work'

    def test_guardrails(self):
        self.target.mkdir()
        (self.target / 'user').write_text('keep')
        with self.assertRaisesRegex(ValueError, 'unrecognized'):
            ws.install(self.target)
        self.assertEqual(list(self.target.iterdir()), [self.target / 'user'])
        (self.root / '.git').mkdir()
        with self.assertRaisesRegex(ValueError, 'outside all Git'):
            ws.install(self.root / 'Nested')

    def publish(self):
        """A small local origin exercises the same Git fetch path as an online update."""
        origin, checkout = self.root / 'origin', self.root / 'dev'
        origin.mkdir()
        for name in ws.ENTRIES:
            src, dst = ws.SOURCE / name, origin / name
            dst.parent.mkdir(exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__'))
            else:
                shutil.copyfile(src, dst)

        def git(*args):
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                            '-c', 'commit.gpgsign=false', *args], cwd=origin, check=True, capture_output=True)

        git('init', '-b', 'main')
        git('add', '.')
        git('commit', '-m', 'baseline')
        git('clone', str(origin), str(checkout))
        self.enterContext(patch.object(ws, 'SOURCE', checkout))
        return origin, checkout, git

    def test_release_may_add_and_drop_entries(self):
        self.publish()
        target, added = self.target, ws.ENTRIES[-1]
        with patch.object(ws, 'ENTRIES', ws.ENTRIES[:-1]):
            ws.install(target)
        self.assertFalse((target / added).exists())
        # A private file in the place of the new entry stops the update before anything is replaced.
        (target / added).write_text('private notes')
        with self.assertRaisesRegex(ValueError, 'Changed workspace entry: ' + added):
            ws.install(target, update=True)
        self.assertEqual((target / added).read_text(), 'private notes')
        self.assertEqual(list((target / 'backups').iterdir()), [])
        (target / added).unlink()
        ws.install(target, update=True)
        self.assertTrue((target / added).is_symlink())
        self.assertEqual((target / added).read_bytes(), (ws.SOURCE / added).read_bytes())
        # Deleting an entry point of the installed release is still reported.
        (target / added).unlink()
        with self.assertRaisesRegex(ValueError, 'Changed workspace entry: ' + added):
            ws.install(target, update=True)
        (target / added).symlink_to('system/' + added)
        # Going back to the release without the entry takes its link away again.
        ws.install(target, rollback=True)
        self.assertFalse((target / added).is_symlink() or (target / added).exists())
        self.assertTrue((target / 'README.md').is_file())

    def test_release_lifecycle(self):
        origin, checkout, git = self.publish()
        target = self.target
        ws.install(target)
        self.assertFalse((target / '.git').exists())
        self.assertTrue((target / '.agents/skills/getting-started/SKILL.md').is_file())
        personal = ['jobs/custom', 'local/profile.json', 'local/connection.json',
                    'local/calibration.sqlite3', '.mcp.json', '.claude/settings.local.json']
        for name in personal:
            (target / name).write_bytes(b'private')
        original = (target / 'README.md').read_bytes()
        (checkout / 'README.md').write_text('local edit')
        (checkout / 'docs/private.txt').write_text('untracked')
        ws.install(target, update=True, local=True)
        self.assertEqual((target / 'README.md').read_text(), 'local edit')
        self.assertFalse((target / 'docs/private.txt').exists())
        ws.install(target, update=True, local=True)
        self.assertEqual(len(list((target / 'backups').iterdir())), 1)
        ws.install(target, rollback=True)
        self.assertEqual((target / 'README.md').read_bytes(), original)
        (origin / 'README.md').write_text('published update')
        git('commit', '-am', 'update')
        ws.install(target, update=True)
        self.assertEqual((target / 'README.md').read_text(), 'published update')
        self.assertEqual((checkout / 'README.md').read_text(), 'local edit')
        (target / 'AGENTS.md').write_text('manual change')
        with self.assertRaisesRegex(ValueError, 'AGENTS.md'):
            ws.install(target, rollback=True)
        self.assertEqual((target / 'AGENTS.md').read_text(), 'manual change')
        for name in personal:
            self.assertEqual((target / name).read_bytes(), b'private')
        self.assertFalse(any((d / 'jobs').exists() for d in (target / 'backups').iterdir()))
