import json
import math
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import client_bridge
import workflow
from dtp import mesh, paths, quality, studio, underside
from tests.test_mesh import binary
from tests.test_screen import screen, box


def collar(taper=False, n=64):
    # Synthetic hollow body, unchanged bore and seat. Start away from world Z zero.
    profile = [(2,3),(5,3),(5,9 if taper else 12),(8,12),(8,14),(2,14)]
    def ring(r,z):
        return [(r*math.cos(math.tau*i/n),r*math.sin(math.tau*i/n),z) for i in range(n)]
    rings = [ring(*point) for point in profile]
    faces = []
    for lower,upper in zip(rings,rings[1:]+rings[:1]):
        for i in range(n):
            a,b,c,d = lower[i-1],lower[i],upper[i],upper[i-1]
            faces.extend([(a,b,c),(a,c,d)])
    return binary(faces)


class Printability(unittest.TestCase):
    def test_ring(self):
        for tapered in (False,True):
            data = collar(tapered)
            info = mesh.topology(data)
            self.assertFalse(info['errors'])
            levels = underside.planes(data,info)
            if tapered:
                self.assertEqual(levels,[])
            else:
                level, = levels
                self.assertEqual(level['z_mm'],9)
                self.assertAlmostEqual(level['ring_width_mm'],3,places=5)
                self.assertAlmostEqual(level['area_mm2'],math.pi*39,delta=.3)
        self.assertIn('taper',quality.plan('boss')['checks']['layer_support']['choice'])
        cube = binary(box())
        self.assertFalse(underside.planes(cube,mesh.topology(cube)))

    @unittest.skipUnless(screen,'optional preview tools')
    def test_review_and_comparison(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(screen,'ROOT',Path(tmp)):
            old, new = (Path(tmp)/'jobs'/name for name in ('old','new'))
            for job in old,new:
                job.mkdir(parents=True)
                (job/'model.stl').write_bytes(collar(job==new))
                (job/'review.json').write_text('{"checks":{}}')
            self.assertIn('missing geometry screen for model.stl',workflow.check(old))
            for job in old,new:
                out = screen.run(job.name, before='old' if job==new else None)
                report = json.loads((out/'screen.json').read_text())
                if job==old:
                    self.assertIn('3.00 mm',report['proposals'][0]['check'])
                else:
                    change = report['comparison']
                    self.assertEqual(change['size_change_mm'],[0,0,0])
                    self.assertEqual(change['levels'][0]['after_mm2'],0)
                    self.assertGreater(change['levels'][0]['before_mm2'],120)
                (job/'review.json').write_text(json.dumps(dict(checks={},screen_report=out.name+'/screen.json')))
                self.assertTrue(any('unresolved finding' in e for e in workflow.check(job)))
                path = out/'decisions.json'
                record = json.loads(path.read_text())
                for row in record['findings']:
                    row.update(decision='retain',reason='Synthetic review',evidence='notes.md')
                path.write_text(json.dumps(record))
                self.assertTrue(any('unresolved finding' in e for e in workflow.check(job)))
                (job/'notes.md').write_text('fixture')
                self.assertEqual(workflow.check(job,design_only=True),[])
                record['screen_sha256'] = 'stale'
                path.write_text(json.dumps(record))
                self.assertIn('missing or stale design review',workflow.check(job))
            (out/'before.stl').write_bytes(collar(True))
            self.assertIn('missing, mismatched or changed geometry screen',workflow.check(new))

    def test_manual_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            model = job/'body.stl'
            model.write_bytes(b'unsupported format')
            record = dict(sha256=workflow.digest(model), reason='Unsupported format',
                          evidence='review.md',status='reviewed')
            (job/'review.json').write_text(json.dumps(dict(checks={},manual_screens={model.name:record})))
            self.assertTrue(workflow.check(job,design_only=True))
            (job/'review.md').write_text('Synthetic independent review')
            self.assertEqual(workflow.check(job,design_only=True),[])
            (job/'screen-1').mkdir()
            (job/'screen-1/screen.json').write_text(json.dumps(dict(file=model.name)))
            self.assertTrue(workflow.check(job,design_only=True))

    def test_discovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(paths,'ROOT',Path(tmp)/'dev'), \
                patch.object(paths,'INSTALLED',False), patch.object(Path,'home',return_value=Path(tmp)):
            daily = Path(tmp)/'DesignToPrint'
            jobs = [root/'jobs'/'Part-R1' for root in (daily,paths.ROOT)]
            for job in jobs:
                job.mkdir(parents=True)
                (job/'review.json').write_text('{}')
            result = client_bridge.call('dtp_find_job',dict(query='part'))
            self.assertEqual(json.loads(result[0]['text']),list(map(str,jobs)))
            with self.assertRaises(ValueError):
                paths.find_jobs(' ')

    def test_studio_preflight_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(studio,'STUDIO',Path(tmp)/'app'), \
                patch.object(studio.subprocess,'run') as launch, patch.object(studio.sys,'platform','linux'):
            self.assertEqual(studio.export_status()['state'],'missing')
            studio.STUDIO.touch()
            with patch.object(studio.os,'access',return_value=False):
                self.assertEqual(studio.export_status()['state'],'denied')
            with patch.object(studio.os,'access',return_value=True):
                self.assertEqual(studio.export_status()['state'],'unverified')
                launch.assert_not_called()
                launch.side_effect = subprocess.CalledProcessError(1,'fixture')
                with self.assertRaisesRegex(ValueError,'Studio export failed'):
                    studio.slice_project(Path(tmp),{}, {})
                launch.assert_called_once()
