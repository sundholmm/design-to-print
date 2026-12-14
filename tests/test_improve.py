from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workflow
import client_bridge
from tests.test_mesh import binary
from tests.test_screen import box, EXAMPLES

try:
    from dtp import improve, screen, support
except ModuleNotFoundError as e:
    if e.name not in ('numpy','PIL','shapely'):
        raise
    improve = None


@unittest.skipUnless(improve, 'optional preview environment')
class ImproveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'profile.example.json').write_text('{}')
        for module in (workflow,screen,improve):
            self.enterContext(patch.object(module,'ROOT',self.root))
        self.jobs = self.root/'jobs'
        self.folder = self.jobs/'source'
        self.folder.mkdir(parents=True)
        self.source = self.folder/'model.stl'

    def test_correct_pose_preserves_source(self):
        # Tall cuboid. All faces planar, larger footprint wins.
        data = binary(box(2,3,5))
        self.source.write_bytes(data)
        r = improve.run('compare', source='source')
        self.assertEqual(len(r['preferred']),2)
        self.assertEqual(r['candidates'][0]['contact_mm2'],6)
        self.assertEqual(r['candidates'][1]['contact_mm2'],15)
        self.assertFalse(r['print_ready'])
        self.assertEqual(data,self.source.read_bytes())
        self.assertTrue((self.jobs/'compare/comparison.png').is_file())
        chosen = self.jobs/r['preferred'][0]
        self.assertIn('missing or changed slice',workflow.check(chosen))
        self.assertFalse(any('correction' in issue for issue in workflow.check(chosen)))
        (chosen/'sections.json').write_text('{}')
        self.assertIn('missing, mismatched or changed correction evidence',workflow.check(chosen))
        with self.assertRaises(FileExistsError):
            improve.run('compare',source='source')

    def test_unchanged_and_not_fixable(self):
        self.source.write_bytes(binary(box()))
        self.assertEqual(improve.run('good',source='source')['status'],'unchanged')
        self.source.write_bytes(binary(box(1,2,3)))
        r = improve.run('thin',source='source',minimum=1.5)
        self.assertEqual(r['status'],'blocked')
        self.assertNotIn('preferred',r)
        self.assertIn('thicken',[p['action'] for p in r['proposals']])
        self.assertEqual(len(r['candidates']),1)

    def test_upside_down(self):
        data = (EXAMPLES/'bracket/model.stl').read_bytes()
        poses = screen.analyze(data)[0]['orientations']['candidates']
        pose = next(r for r in poses if r['up']=='-Y')
        tilted = support.oriented(data,pose)
        self.source.write_bytes(tilted)
        r = improve.run('turn',source='source')
        self.assertEqual(r['status'],'compared')
        initial,after = r['candidates']
        self.assertGreater(initial['peak_exposed_mm2'],900)
        self.assertEqual(after['exposed_sections'],0)
        self.assertAlmostEqual(initial['sampled_minimum_mm'],after['sampled_minimum_mm'])
        self.assertEqual(tilted,self.source.read_bytes())

    def test_invalid_inputs_and_interruption(self):
        for name,source in [('../job','source'),('safe','../other'),('safe',None)]:
            with self.assertRaises(ValueError):
                client_bridge.improve(name,source)
        self.source.write_bytes(b'bad export')
        r = improve.run('invalid-mesh',source='source')
        self.assertEqual(r['status'],'incomplete')
        self.assertNotIn('preferred',r)
        with patch.object(improve,'assess',side_effect=KeyboardInterrupt):
            r = improve.run('interrupted',source='source')
        self.assertEqual(r['status'],'incomplete')
        self.assertNotIn('preferred',r)
