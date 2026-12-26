"""Saved print results. Synthetic jobs only."""
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

import client_bridge
from dtp import lessons, mechanics as m
from tests.test_mechanics import snap_record

FACT = ['Seats fully and lifts off by hand']


class Lessons(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def job(self, name, slices=('part.gcode.3mf',), filaments=('Synthetic ABS',), record=None, age=0):
        job = self.root/'jobs'/name
        job.mkdir(parents=True)
        (job/'review.json').write_text(json.dumps(dict(schema=3, sliced_file='', mechanics=record or {})))
        for i, file in enumerate(slices):
            path = job/file
            path.parent.mkdir(exist_ok=True)
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('Metadata/project_settings.config', json.dumps(
                    dict(filament_settings_id=list(filaments), print_settings_id='Synthetic 0.20 mm', revision=i)))
            os.utime(path, (time.time()-age*86400,)*2)
        return job

    def test_conditions_come_from_the_job(self):
        self.job('one', record=snap_record())
        row = lessons.save(self.root, 'one', 'worked', facts=FACT, sizes=dict(bore=40.4), slice_file='part.gcode.3mf', feature='arm-1')
        self.assertEqual((row['kind'], row['alignment'], row['material'], row['process'], row['sizes']),
                         ('snap', 0, 'Synthetic ABS', 'Synthetic 0.20 mm', dict(bore=40.4)))
        again = lessons.save(self.root, 'one', 'worked', facts=FACT, sizes=dict(bore=40.4), slice_file='part.gcode.3mf', feature='arm-1')
        self.assertEqual(again['id'], row['id'])
        self.assertEqual(len(lessons.listed(self.root, 'latch', 'abs')), 1)
        self.assertEqual(lessons.listed(self.root, 'boss'), [])
        # Two filaments do not say which one a part used.
        self.job('two', filaments=('A', 'B'))
        self.assertIsNone(lessons.save(self.root, 'two', 'worked', facts=FACT, slice_file='part.gcode.3mf')['material'])

    def test_bad_input_is_refused(self):
        self.job('one')
        for change in (dict(name='../one'), dict(name='none'), dict(result='good'), dict(facts=[]), dict(facts=[' ']), dict(kind='lid'),
                       dict(sizes=dict(bore=float('nan'))), dict(slice_file='../two.3mf'), dict(slice_file='none.3mf'), dict(feature='arm-9')):
            with self.subTest(change), self.assertRaises(ValueError):
                lessons.save(self.root, **(dict(name='one', result='worked', facts=FACT) | change))
        self.assertEqual(lessons.rows(self.root), [])

    def test_sent_waits_for_its_own_slice(self):
        self.job('one', ('a.gcode.3mf', 'r2/b.gcode.3mf'))
        self.assertEqual(lessons.pending(self.root)['sliced'], ['one'])
        for file in ('a.gcode.3mf', 'r2/b.gcode.3mf'):
            lessons.save(self.root, 'one', 'sent', slice_file=file)
        waiting = lessons.pending(self.root)
        self.assertEqual((len(waiting['printed']), waiting['sliced']), (2, []))
        first = lessons.save(self.root, 'one', 'failed', facts=['Too tight to remove'], slice_file='a.gcode.3mf')
        left, = lessons.pending(self.root)['printed']
        self.assertNotEqual(left['slice_sha256'], first['slice_sha256'])
        lessons.save(self.root, 'one', 'skipped', slice_file='r2/b.gcode.3mf')
        self.assertEqual(lessons.pending(self.root)['printed'], [])
        self.assertEqual(len(lessons.listed(self.root)), 1)
        lessons.save(self.root, 'one', 'sent', slice_file='a.gcode.3mf')
        self.assertEqual(len(lessons.pending(self.root)['printed']), 1)

    def test_recent_slices_only(self):
        self.job('old', age=lessons.RECENT_DAYS+1)
        self.job('unsliced', ())
        for i in range(lessons.SHOWN+2):
            self.job(f'job-{i}', age=i+1)
        found = lessons.pending(self.root)
        self.assertEqual((found['sliced'][0], len(found['sliced']), found['more_sliced']), ('job-0', lessons.SHOWN, 2))
        lessons.save(self.root, 'job-0', 'not_printed')
        self.assertNotIn('job-0', lessons.pending(self.root)['sliced'])
        # A new slice after the last saved result counts again.
        os.utime(self.root/'jobs/job-0/part.gcode.3mf', (time.time()+60,)*2)
        self.assertEqual(lessons.pending(self.root)['sliced'][0], 'job-0')

    def test_a_recorded_failure_answers_a_sent_print(self):
        self.job('one')
        lessons.save(self.root, 'one', 'sent', slice_file='part.gcode.3mf')
        m.history(self.root, dict(kind='snap', section={}, facts=['Broke'], hypotheses=[], source='one'))
        with patch.object(lessons, 'moment', side_effect=lambda text, seen=iter(range(9, 0, -1)): next(seen)):
            self.assertEqual(lessons.pending(self.root)['printed'], [])

    def test_results_inform_and_never_gate(self):
        def review():
            return m.review(dict(schema=3, mechanics=snap_record()), lambda name: None, 'preflight', self.root)[:2]
        errors, before = review()
        self.job('source-part')
        for kind, result in (('clip', 'worked'), ('fit', 'failed'), ('boss', 'worked'), ('surface', 'worked')):
            lessons.save(self.root, 'source-part', result, kind, FACT, dict(gap=.2))
        after = review()
        self.assertEqual(after[0], errors)
        added = [n for n in after[1] if n not in before]
        self.assertEqual(len(added), 2)
        self.assertTrue(all('gap 0.2' in n and 'never a pass' in n and 'source-part' not in n for n in added))

    def test_client_tool(self):
        self.job('one')
        with patch.object(client_bridge, 'ROOT', self.root):
            def call(**args):
                return json.loads(client_bridge.call('dtp_lessons', args)[0]['text'])
            self.assertEqual(call(action='save', job='one', result='worked', kind='fit', facts=FACT)['kind'], 'fit')
            self.assertEqual(len(call(action='list', kind='fit')), 1)
            self.assertEqual(call(action='pending')['printed'], [])
            with self.assertRaises(ValueError):
                call(action='pending', job='one')
        self.assertIn('dtp_lessons', {t['name'] for t in client_bridge.TOOLS})


if __name__ == '__main__':
    unittest.main()
