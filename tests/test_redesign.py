from dataclasses import asdict
import json
from itertools import product
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import client_bridge
from dtp import redesign
from dtp.organizer import Brief, measure
from tests.test_mesh import binary
import workflow

try:
    from dtp import preview
except ModuleNotFoundError as e:
    if e.name not in ('shapely', 'PIL', 'numpy'):
        raise
    preview = None


def tray(center, divider=3):
    # Independent grid fixture. Shared cell faces cancel. Include extra vertical
    # subdivision so a vertex at pocket mid-height is not mistaken for a floor.
    a = 60-center/2
    axes = [[0, 3, a-divider, a, 120-a, 120+divider-a, 117, 120], [0,3,77,80], [0,4,23,42]]
    cells = {c for c in product(range(7), range(3), range(3))
             if not (c[2] and c[1] == 1 and c[0] % 2)}
    triangles = []
    for cell in cells:
        for i, sign in product(range(3), (-1,1)):
            neighbor = list(cell)
            neighbor[i] += sign
            if tuple(neighbor) in cells:
                continue
            quad = []
            for u,v in [(0,0),(1,0),(1,1),(0,1)]:
                idx = list(cell)
                idx[i] += int(sign > 0)
                idx[(i+1)%3] += u
                idx[(i+2)%3] += v
                quad.append(tuple(axis[j] for axis,j in zip(axes,idx)))
            if sign < 0:
                quad.reverse()
            a0,b,c,d = quad
            triangles.extend([(a0,b,c),(c,d,a0)])
    return binary(triangles)


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'profile.example.json').write_text('{}')
        self.jobs = self.root/'jobs'
        self.enterContext(patch.object(workflow, 'ROOT', self.root))
        self.enterContext(patch.object(redesign, 'ROOT', self.root))
        self.enterContext(patch.object(redesign, 'capture'))

    def test_infeasible_without_cad(self):
        with patch.object(redesign, 'build') as build:
            result = redesign.run('short', Brief(length=115))
        build.assert_not_called()
        self.assertEqual(result['status'], 'infeasible')
        self.assertIn('short by 2 mm', result['reason'])
        self.assertFalse(result['print_ready'])

    def test_parameters(self):
        for bad in [True, float('nan'), float('inf'), -1, 0, 1.0001, '12']:
            with self.assertRaises(ValueError):
                Brief(wall=bad)
        with self.assertRaises(ValueError):
            Brief(floor=42)
        self.assertEqual(Brief().correction([32,44,32]), 38)
        self.assertEqual(Brief(length=117).largest_center, 35)
        with self.assertRaises(ValueError):
            redesign.run('../outside', Brief())
        with self.assertRaises(ValueError):
            client_bridge.redesign('bad', seed='--help', **asdict(Brief()))
        with self.assertRaises(ValueError):
            client_bridge.redesign('missing')
        self.assertEqual(redesign.run('bad', Brief(), seed=109)['status'], 'invalid_layout')

    def test_failure_is_not_a_revision(self):
        for i,(exc, status) in enumerate([(FileNotFoundError(), 'tool_failure'),
                                          (KeyboardInterrupt(), 'interrupted'),
                                          (ValueError('export'), 'verification_failed')]):
            with patch.object(redesign, 'build', side_effect=exc) as build:
                result = redesign.run(f'x{i}', Brief())
            self.assertEqual(result['status'], status)
            self.assertEqual(build.call_count, 1)
            self.assertNotIn('selected', result)

    def test_existing_job_preserved(self):
        original = self.jobs/'study-r1'
        original.mkdir(parents=True)
        (original/'model.sc').write_bytes(b'original')
        self.assertEqual(redesign.run('study', Brief())['status'], 'collision')
        self.assertEqual((original/'model.sc').read_bytes(), b'original')

    @unittest.skipUnless(preview, 'optional preview environment')
    def test_same_volume_wrong_opening(self):
        a,b = [measure(tray(n), Brief(), n) for n in (28,35)]
        self.assertAlmostEqual(a['mesh']['signed_mm3'], b['mesh']['signed_mm3'])
        self.assertEqual(a['openings_mm'], [40,28,40])
        self.assertEqual(b['walls_mm'], [3]*10)
        with self.assertRaisesRegex(ValueError, 'openings'):
            measure(tray(28), Brief(), 35)

    @staticmethod
    def fixture(job, brief, center):
        data = tray(center)
        (job/'model.stl').write_bytes(data)
        redesign.write(job/'model.json', brief.script(center))
        for filename in ('model.sc', 'model.step', 'model-expected.json', 'model-stages.json',
                         'trial.json', 'trial.stl', 'restored.stl', 'measurements.json',
                         'top.png', 'iso.png', 'front.png', 'right.png'):
            (job/filename).write_bytes(b'synthetic')
        return measure(data, brief, center) | dict(cad_cut_mm=brief.layout(center))

    @unittest.skipUnless(preview, 'optional preview environment')
    def test_loop(self):
        with patch.object(redesign, 'build', self.fixture):
            r = redesign.run('study', Brief())
            self.assertEqual(r['selected'], 'study-r2')
            self.assertEqual(r['attempts'][1]['observed'], [36.5,35,36.5])
            self.assertEqual(r['attempts'][0]['requirements_sha256'],r['attempts'][1]['requirements_sha256'])
            self.assertEqual((self.jobs/'study-r1/model.stl').read_bytes(), tray(28))
            self.assertTrue((self.jobs/'study/comparison.png').is_file())
            self.assertIn('missing or changed slice', workflow.check(self.jobs/'study-r2'))
            self.assertEqual(redesign.run('one', Brief(), attempts=1)['status'], 'budget')
            resumed = redesign.run('continue', Brief(), resume='one')
            self.assertEqual(resumed['attempts'][0]['parent'],'one-r1')
            self.assertEqual(resumed['selected'],'continue-r1')
            (self.jobs/'one-r1/model.stl').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'Stale'):
                redesign.run('blocked', Brief(), resume='one')
            self.assertEqual(len(redesign.run('good', Brief(), seed=36)['attempts']), 1)
            with patch.object(Brief, 'correction', side_effect=[30,28]):
                self.assertEqual(redesign.run('cycle', Brief(), attempts=3)['status'], 'repeated_state')
            with patch.object(Brief, 'correction', return_value=26):
                self.assertEqual(redesign.run('worse', Brief())['status'], 'no_improvement')

    @unittest.skipUnless(preview, 'optional preview environment')
    def test_interruption_after_first_revision(self):
        def interrupted(job, brief, center):
            if center != 28:
                raise KeyboardInterrupt
            return self.fixture(job, brief, center)

        with patch.object(redesign, 'build', interrupted):
            result = redesign.run('stop', Brief())
        self.assertEqual(result['status'], 'interrupted')
        self.assertEqual(result['attempts'][0]['deficits'], [0,7,0])
        self.assertEqual((self.jobs/'stop-r1/model.stl').read_bytes(), tray(28))
        self.assertNotIn('selected', result)

    @unittest.skipUnless(preview, 'optional preview environment')
    def test_stale_review(self):
        with patch.object(redesign, 'build', self.fixture):
            redesign.run('audit', Brief())
        job = self.jobs/'audit-r2'
        self.assertIn('unresolved organizer geometry', workflow.check(self.jobs/'audit-r1'))
        self.assertFalse(any('organizer' in error for error in workflow.check(job)))
        (job/'model.stl').write_bytes(tray(28))
        self.assertIn('missing or changed organizer evidence: model.stl', workflow.check(job))
        (job/'model.stl').write_bytes(tray(35))
        (job/'front.png').unlink()
        self.assertIn('missing or changed organizer evidence: front.png', workflow.check(job))
        review = json.loads((job/'review.json').read_text())
        review['revision'] = 'another'
        redesign.write(job/'review.json', review)
        self.assertIn('missing or mismatched organizer revision', workflow.check(job))
