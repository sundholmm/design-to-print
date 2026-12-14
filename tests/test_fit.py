import unittest

from dtp.fit import problems


class FitTests(unittest.TestCase):
    def setUp(self):
        self.item = dict(name='socket', scale=1, spec='spec.md', dimensions='resolved',
                         result='passed', observation='trial.md')
        self.plan = dict(kind='assembly', interfaces=[self.item])

    def check(self):
        return problems(self.plan, lambda path: path in ('spec.md', 'trial.md'))

    def test_require_every_interface(self):
        self.assertEqual(self.check(), [])
        self.plan['interfaces'].append(dict(self.item, name='lug', result='failed'))
        self.assertIn('lug needs a successful physical coupon record', self.check())

    def test_hold_full_part(self):
        for key, value in [('scale', .5), ('scale', True), ('result', 'failed'),
                           ('dimensions', 'estimated'), ('observation', 'missing'), ('spec', None)]:
            with self.subTest(key=key):
                self.plan['interfaces'] = [dict(self.item, **{key: value})]
                self.assertTrue(self.check())

    def test_first_coupon(self):
        self.item.update(dimensions='estimated', result='pending', observation=None)
        self.plan['kind'] = 'coupon'
        self.assertEqual(self.check(), [])
        self.item['scale'] = .5
        self.assertTrue(self.check())

    def test_unclassified(self):
        self.plan['kind'] = 'standalone'
        self.assertTrue(self.check())
        self.plan.update(kind='pending', interfaces=[])
        self.assertTrue(self.check())


class SnapTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        import tempfile
        from pathlib import Path
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.mesh = Path(folder.name)/'part.stl'
        self.mesh.write_bytes(b'current revision')
        self.record = dict(basis='replacement', mesh='part.stl',
                           sha256=hashlib.sha256(self.mesh.read_bytes()).hexdigest(),
                           sections='sections.md', reference='original.md', flex_review='motion.md',
                           travel_mm=.2, available_mm=.3)
        for key in ('root_width', 'root_thickness', 'hook_width', 'hook_thickness'):
            self.record[key] = dict(target_mm=2, cad_mm=2, tolerance_mm=.05, datum='midpoint',
                                    source='original.md', basis='measured')
        self.item = dict(name='Panel snap', scale=1, spec='brief.md', snap=self.record)
        self.plan = dict(kind='coupon', interfaces=[self.item])

    def check(self):
        files = dict.fromkeys(['brief.md', 'original.md', 'motion.md', 'sections.md'], True)
        files['part.stl'] = self.mesh
        return problems(self.plan, files.get)

    def test_scale_and_brief_alone_insufficient(self):
        del self.item['snap']
        self.assertIn('snap section evidence', self.check()[0])

    def test_match_and_physical_failure(self):
        self.assertEqual(self.check(), [])
        self.item['result'] = 'failed'
        self.assertIn('Panel snap failed physical trial', self.check())

    def test_missing_inferred_and_mismatched(self):
        for key, value in [('datum', ''), ('basis', 'estimated'), ('cad_mm', 1.1),
                           ('source', 'missing'), ('tolerance_mm', float('nan')), ('target_mm', True)]:
            with self.subTest(key=key):
                row = self.record['root_thickness']
                old = row[key]
                row[key] = value
                self.assertTrue(self.check())
                row[key] = old

    def test_clearance_and_stale_mesh(self):
        self.record['available_mm'] = .1
        self.assertTrue(self.check())
        self.record['available_mm'] = .3
        self.mesh.write_bytes(b'revision two')
        self.assertTrue(self.check())
