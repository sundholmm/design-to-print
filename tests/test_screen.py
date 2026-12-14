import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import client_bridge
import workflow
from tests.test_mesh import binary, FACES
from tests.fixtures import partitioned_box

try:
    import numpy as np
    from dtp import screen
    from dtp.thickness import BoundsTree
except ModuleNotFoundError as e:
    if e.name not in ('numpy','PIL','shapely'):
        raise
    screen = None

EXAMPLES = Path(__file__).resolve().parents[1]/'examples'


def box(x=10,y=10,z=10):
    pts = [(i*x,j*y,k*z) for k in (0,1) for j in (0,1) for i in (0,1)]
    triangles = []
    for a,b,c,d in [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]:
        triangles.extend([(pts[a],pts[b],pts[c]),(pts[a],pts[c],pts[d])])
    return triangles


def assess(data,**options):
    return screen.analyze(data,**options)[0]


@unittest.skipUnless(screen, 'optional preview tools')
class Screens(unittest.TestCase):
    def test_cube(self):
        r = assess(binary(box()))
        self.assertAlmostEqual(r['thickness']['minimum_mm'],10)
        self.assertNotIn('design', r['thickness'])
        self.assertEqual(r['thickness']['unknown'],0)
        self.assertEqual(len(r['orientations']['shortlist']),6)
        for row in r['orientations']['candidates']:
            self.assertAlmostEqual(row['contact_mm2'],100)
            self.assertAlmostEqual(row['projected_down_mm2'],0)
            self.assertAlmostEqual(row['centroid_margin_mm'],5)
            self.assertAlmostEqual(np.linalg.det(row['rotation']),1)
        self.assertEqual(r['root_edges'],0)
        for p in r['profiles'].values():
            self.assertIsNone(p['neck'])
            np.testing.assert_allclose(p['areas_mm2'],100)

    def test_fin_widths_and_air(self):
        data = (EXAMPLES/'detail/model.stl').read_bytes()
        r,tree,samples,*_ = screen.analyze(data,line=.42,minimum=.3)
        p,ids,_,values = samples
        for i in range(9):
            chosen = (np.abs(p[:,0]-(1+2*i))<.4)&(p[:,1]>1.1)&(np.abs(tree.normal[ids,0])>.99)
            self.assertTrue(chosen.any())
            np.testing.assert_allclose(values[chosen],.20+.05*i,atol=.00001)
        a,b = r['thickness'],assess(data,line=.32,minimum=.3)['thickness']
        self.assertAlmostEqual(a['minimum_mm'],.2,places=5)
        self.assertEqual(a['minimum_mm'],b['minimum_mm'])
        self.assertEqual(a['design'],b['design'])
        self.assertAlmostEqual(a['line']['below_surface_mm2'],100)
        self.assertAlmostEqual(b['line']['below_surface_mm2'],60)
        self.assertGreater(r['root_edges'],0)
        self.assertIsNotNone(r['profiles']['X']['neck'])

    def test_bracket(self):
        r = assess((EXAMPLES/'bracket/model.stl').read_bytes(),angle=45)
        self.assertAlmostEqual(r['thickness']['minimum_mm'],4,places=4)
        self.assertGreater(r['thickness']['unknown'],0)
        self.assertGreater(r['root_edges'],0)
        self.assertAlmostEqual(r['longest_root']['turn_deg'],90)
        self.assertEqual(r['orientations']['shortlist'],['+Z'])
        plus,minus = r['orientations']['candidates'][:2]
        self.assertEqual(plus['review_area_mm2'],0)
        self.assertGreater(minus['review_area_mm2'],900)

    def test_angle_and_tension(self):
        data = binary(box(2,3,5))
        r = assess(data,tension=[1,0,0],up=[1,0,1],angle=40)
        custom = r['orientations']['candidates'][-1]
        self.assertAlmostEqual(custom['max_angle_deg'],45)
        self.assertEqual(custom['contact_mm2'],0)
        self.assertTrue(custom['warnings'])
        self.assertGreater(custom['review_area_mm2'],0)
        self.assertEqual(r['orientations']['shortlist'],['+Y','-Y'])
        self.assertEqual(assess(data)['orientations']['shortlist'],['+X','-X'])

    def test_partitioned_box(self):
        r = assess(partitioned_box(28))
        self.assertEqual(r['orientations']['shortlist'],['+Z'])
        self.assertAlmostEqual(r['thickness']['minimum_mm'],3)
        self.assertEqual(r['orientations']['candidates'][0]['contact_mm2'],9600)

    def test_resolution_reuse(self):
        from dtp.support import triangles
        tree = BoundsTree(triangles(partitioned_box(28))/8)
        for scale in (.8, 2, 6, 100):
            with self.subTest(scale=scale):
                independent = (tree.samples(scale),tree.samples(2*scale))
                with patch.object(tree,'trace',wraps=tree.trace) as trace:
                    paired = tree.paired_samples(scale)
                for actual, expected in zip(paired, independent):
                    for left, right in zip(actual,expected):
                        np.testing.assert_array_equal(left,right)
                rays = sum(len(c.args[0]) for c in trace.call_args_list)
                self.assertEqual(rays, sum(len(s[0]) for s in independent)
                                 - int((tree.area <= scale**2).sum()))

    def test_first_exit(self):
        # Even if the first hit grazes a face, never substitute a farther hit.
        tree = BoundsTree(np.array([[[0,0,0],[1,0,0],[0,1,0]],
                                    [[0,0,1],[1,0,5],[0,1,1]],
                                    [[0,0,6],[1,0,6],[0,1,6]]],dtype=float))
        d = tree.trace(np.array([[.2,.3,0]]),np.array([[0.,0.,1.]]),np.array([0]))
        self.assertTrue(np.isnan(d[0]))

    def test_invalid_inputs(self):
        for data in [b'',binary(FACES[:-1]),binary(box()+box())]:
            with self.assertRaises(ValueError):
                assess(data)
        for opt in [dict(minimum=-1),dict(line=float('nan')),dict(angle=91),dict(up=[0,0,0]),
                    dict(spacing=.00001),dict(tension=[0,0,float('inf')])]:
            with self.assertRaises(ValueError):
                assess(binary(box()),**opt)
        for name,file in [('../hidden','model.stl'),('a','../bad.stl')]:
            with self.assertRaises(ValueError):
                screen.run(name,file)
            with self.assertRaises(ValueError):
                client_bridge.screen(name,file)

    def test_fresh_report(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screen,'ROOT',Path(tmp)):
            job = Path(tmp)/'jobs'/'one'
            job.mkdir(parents=True)
            data = binary(box())
            (job/'model.stl').write_bytes(data)
            (job/'link.stl').symlink_to(job/'model.stl')
            with self.assertRaises(ValueError):
                screen.run('one','link.stl')
            a,b = screen.run('one'),screen.run('one')
            self.assertNotEqual(a,b)
            self.assertEqual((job/'model.stl').read_bytes(),data)
            self.assertTrue((a/'screen.png').read_bytes().startswith(b'\x89PNG'))
            self.assertFalse(json.loads((a/'screen.json').read_text())['print_ready'])
            (job/'review.json').write_text(json.dumps(dict(checks={},screen_report=a.name+'/screen.json')))
            issue = 'missing, mismatched or changed geometry screen'
            self.assertNotIn(issue,workflow.check(job))
            (job/'model.stl').write_bytes(binary(box(11)))
            self.assertIn(issue,workflow.check(job))
            (job/'model.stl').write_bytes(data)
            (a/'screen.png').unlink()
            self.assertIn(issue,workflow.check(job))
            with np.load(a/'samples.npz') as arrays:
                self.assertEqual(len(arrays['angle_+Z']),12)
