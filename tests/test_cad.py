import unittest
from dtp.cad import compare


def summary(depth):
    body = dict(name='Block', faces=6, closed=True, volume_mm3=depth,
                bbox=dict(min=[0, 0, 0], max=[1, 1, depth]))
    return dict(body_count=1, bodies=[body])


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(before=summary(1), after=summary(1),
                         trial=dict(measure=summary(2), errors=[]))

    def verify(self):
        return compare(self.data, 'Block', 'z', 1, 2, .001)

    def test_trial(self):
        self.assertEqual(self.verify()['observed_mm'], [1, 2, 1])
        self.data['trial']['measure'] = summary(1)
        with self.assertRaises(ValueError):
            self.verify()

    def test_dependent_body_loses_faces(self):
        for state in (self.data['before'], self.data['trial']['measure'], self.data['after']):
            state['body_count'] = 2
            state['bodies'].append(dict(state['bodies'][0], name='Insert', faces=30))
        self.data['trial']['measure']['bodies'][1]['faces'] = 12
        with self.assertRaisesRegex(ValueError, 'Insert: 30 to 12'):
            self.verify()

    def test_restore(self):
        self.data['after']['bodies'][0]['volume_mm3'] = .99
        with self.assertRaises(ValueError):
            self.verify()

    def test_rebuild(self):
        self.data['trial']['errors'].append('failed')
        with self.assertRaises(ValueError):
            self.verify()
        self.data['trial']['errors'].clear()
        self.data['before']['bodies'][0]['closed'] = False
        with self.assertRaises(ValueError):
            self.verify()
