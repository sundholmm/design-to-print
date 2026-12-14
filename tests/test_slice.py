import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import workflow
from dtp.slice import plate_payload


class SliceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / 'profile.example.json').write_text('{}')
        self.job = root / 'jobs/example'
        with patch.object(workflow, 'ROOT', root):
            workflow.init(self.job)
        self.path = self.job / 'sample.3mf'
        self.review = self.job / 'review.json'
        self.data = json.loads(self.review.read_text())
        self.data.update(fit_plan=dict(kind='standalone', interfaces=[]), revision='a', plate='2', sliced_file=self.path.name)
        for check in self.data['checks'].values():
            check.update(status='pass', evidence='brief.md')

    def check(self):
        self.data['sha256'] = workflow.digest(self.path)
        self.review.write_text(json.dumps(self.data))
        return workflow.check(self.job)

    def test_selected_plate(self):
        with zipfile.ZipFile(self.path, 'w') as archive:
            archive.writestr('Metadata/plate_2.gcode', 'G1 X12.3 Y8 E0.05\n')
        self.assertEqual(self.check(), [])
        self.data['plate'] = '1'
        self.assertIn('missing or invalid selected plate G-code', self.check())

    def test_first_snap_coupon_requires_sections_before_and_after_slicing(self):
        mesh = self.job / 'sample.stl'
        mesh.write_bytes(b'synthetic geometry')
        self.data['manual_screens'] = {mesh.name: dict(
            sha256=workflow.digest(mesh), status='reviewed', evidence='brief.md', reason='fixture')}
        self.data['fit_plan'] = dict(kind='coupon', interfaces=[
            dict(name='Panel snap', scale=1, spec='brief.md'),
            dict(name='Pilot', scale=1, spec='brief.md')])
        self.review.write_text(json.dumps(self.data))
        errors = workflow.check(self.job, design_only=True)
        self.assertEqual(len(errors), 1)
        self.assertIn('Panel snap needs snap section evidence', errors[0])
        with zipfile.ZipFile(self.path, 'w') as archive:
            archive.writestr('Metadata/plate_2.gcode', 'G1 X1 E1')
        self.assertEqual(self.check(), errors)

    def test_fit_plan_and_legacy_review(self):
        with zipfile.ZipFile(self.path, 'w') as archive:
            archive.writestr('Metadata/plate_2.gcode', 'G1 X1 E1')
        interface = dict(name='socket', scale=1, spec='brief.md', dimensions='resolved',
                         result='passed', observation='trial.md')
        self.data['fit_plan'] = dict(kind='assembly', interfaces=[interface])
        self.assertIn('socket needs a successful physical coupon record', self.check())
        (self.job / 'trial.md').write_text('Synthetic fixture')
        self.assertEqual(self.check(), [])
        del self.data['fit_plan']
        self.assertIn('missing fit plan', self.check())
        del self.data['schema']
        self.assertEqual(self.check(), [])

    def test_unsliced(self):
        self.path.write_bytes(b'broken')
        self.assertFalse(plate_payload(self.path, 2))
        with zipfile.ZipFile(self.path, 'w') as archive:
            archive.writestr('3D/3dmodel.model', '<model/>')
            archive.writestr('Metadata/plate_2.gcode', '; G1 X2 E1\nG1 X3 ; E2')
        self.assertTrue(self.check())

    def test_escape_and_malformed(self):
        self.path.write_bytes(b'broken')
        (self.job / 'escape').symlink_to(self.job.parents[1] / 'profile.example.json')
        for evidence in ('escape', '../example/brief.md', str(self.job / 'brief.md'), None):
            self.data['checks']['fit']['evidence'] = evidence
            self.assertIn('fit', self.check())
        self.review.write_text('[]')
        self.assertTrue(workflow.check(self.job))
        self.review.write_text('{')
        self.assertTrue(workflow.check(self.job))
