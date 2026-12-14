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
            # A new job cannot pass while its function is unclassified.
            pending = ['classify the part as functional or decorative before CAD (function pending)']
            self.assertEqual(w.check(job), pending)
            self.assertEqual(w.check(job, stage='preflight'), pending)
            self.assertIn('Function, loads and print orientation', (job / 'brief.md').read_text())
            data['mechanics'] = dict(version=1, classification='decorative', exemption='Synthetic ornament without loads')
            report.write_text(json.dumps(data))
            self.assertEqual(w.check(job), [])
            self.assertEqual(w.report(job, 'check')['scope'], 'full part')
            # Evidence from removed part-specific tools can no longer be validated, so it never passes.
            for key in w.RETIRED:
                report.write_text(json.dumps(data | {key: 'anything'}))
                self.assertTrue(any(issue.startswith(key) for issue in w.check(job)))
            report.write_text(json.dumps(data))
            part.write_text('; changed')
            self.assertIn('missing or changed slice', w.check(job))
            (job / 'brief.md').unlink()
            self.assertIn('fit', w.check(job))
