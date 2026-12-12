import json
from pathlib import Path
import tempfile
import unittest

from dtp.local import doctor, history, setup


class LocalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'profile.example.json').write_text('{}')
        setup(self.root)
        self.profile = self.root / 'local/profile.json'

    def test_preserve_and_redact(self):
        self.profile.write_text('{"extra":"private-marker","nozzle_mm":true}')
        setup(self.root)
        self.assertIn('private-marker', self.profile.read_text())
        result = doctor(self.root)
        self.assertNotIn('private-marker', str(result))
        self.assertIn('nozzle_mm', result['missing_fields'])
        self.profile.write_text('[')
        self.assertIn('profile_error', doctor(self.root))

    def test_log(self):
        job = self.root / 'jobs/sample'
        job.mkdir()
        (job / 'review.json').write_text('{}')
        trial = ('sample', 'pin', 'Z', 5, 5.2)
        self.assertEqual(history(self.root), [])
        with self.assertRaises(ValueError):
            history(self.root, trial)
        self.profile.write_text(json.dumps(dict(printer='P2S', machine_preset='m', nozzle_mm=.4,
            plate='p', filament_preset='f', process_preset='s', extra='private-marker')))
        history(self.root, trial)
        self.profile.write_text('{}')
        rows = history(self.root)
        self.assertAlmostEqual(rows[0]['deviation_mm'], .2)
        self.assertNotIn('private-marker', str(rows))
