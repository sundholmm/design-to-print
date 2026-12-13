import json
from pathlib import Path
import tempfile
import unittest

from dtp.local import camera_ffmpeg, doctor, history, setup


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

    def test_camera_ffmpeg(self):
        self.assertEqual(camera_ffmpeg(b'ffmpeg version 9.1 Copyright'), ('9.1', 'ok'))
        self.assertEqual(camera_ffmpeg(b'ffmpeg version n8.0-3-gabc')[1], 'ok')
        version, state = camera_ffmpeg(b'ffmpeg version 6.1.1 Copyright')
        self.assertEqual(version, '6.1')
        self.assertTrue(state.startswith('too old'))
        self.assertTrue(camera_ffmpeg(None)[1].startswith('missing'))
        self.assertTrue(camera_ffmpeg(b'ffmpeg version N-1-gabc')[1].startswith('unrecognised'))
        self.assertIn('camera_ffmpeg', doctor(self.root))

    def test_coupon_advice(self):
        from dtp.engineering import fit
        from dtp.local import FIELDS
        self.profile.write_text(json.dumps({k:.4 if k=='nozzle_mm' else 'test' for k in FIELDS}))
        conditions = dict(material_lot='PLA-1',conditioning='sealed',process='0.2 layer 3 walls')
        a = dict(feature='slot',orientation='up',nominal_mm=2.2,tolerance_mm=.05)
        b = dict(feature='blade',orientation='flat',nominal_mm=2,tolerance_mm=.05)
        def advice():
            return fit(a,b,conditions=conditions,root=self.root)['advice']
        for name in ('one','two'):
            job = self.root/'jobs'/name
            job.mkdir()
            (job/'review.json').write_text('{}')
            for _ in range(2):
                history(self.root,(name,'slot','up',2.2,2.1),conditions=conditions)
                history(self.root,(name,'blade','flat',2,2.05),conditions=conditions)
            if name=='one':
                self.assertEqual(advice()['status'],'pending')
        self.assertAlmostEqual(advice()['trial_total_gap_change_mm'],.15)
        self.assertFalse(fit(a,b,conditions=conditions,root=self.root)['fit_verified'])
        for key in conditions:
            self.assertEqual(fit(a,b,conditions=conditions|{key:'other'},root=self.root)['advice']['status'],'pending')
        self.assertEqual(fit(a,b,root=self.root)['advice']['status'],'pending')
        with self.assertRaises(ValueError):
            fit(a,b,root=self.root,conditions={})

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
