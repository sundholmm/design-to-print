import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import workflow as w


class TestGate(unittest.TestCase):
    def test_revision(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(w, 'ROOT', Path(tmp)):
            (w.ROOT / 'profile.example.json').write_text('{}')
            job = w.ROOT / 'jobs/test'
            w.init(job)
            self.assertIn('mesh', w.check(job))
            with self.assertRaises(FileExistsError):
                w.init(job)
            report = job / 'review.json'
            data = json.loads(report.read_text())
            part = job / 'test.gcode'
            part.write_text('; synthetic fixture')
            data.update(fit_plan=dict(kind='standalone', interfaces=[]), revision='a', plate='1', sliced_file=part.name, sha256=w.digest(part))
            for item in data['checks'].values():
                item.update(status='pass', evidence='brief.md')
            report.write_text(json.dumps(data))
            self.assertEqual(w.check(job), [])
            part.write_text('; changed')
            self.assertIn('missing or changed slice', w.check(job))
            (job / 'brief.md').unlink()
            self.assertIn('fit', w.check(job))
