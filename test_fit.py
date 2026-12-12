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
