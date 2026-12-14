import json
from pathlib import Path
import subprocess
import sys
import unittest

import client_bridge
from dtp import quality


EXAMPLE = Path(__file__).resolve().parents[1] / 'docs/quality-example.json'


class QualityTests(unittest.TestCase):
    def test_beginner(self):
        checks = quality.plan('A desk organizer with lettering')['checks']
        self.assertTrue({'form', 'orientation', 'seams', 'process', 'bed', 'pockets', 'detail'} <= checks.keys())
        self.assertNotIn('load', checks)
        stand = quality.plan('A black headphone stand')['checks']
        self.assertTrue({'stand', 'load', 'curves'} <= stand.keys())
        self.assertNotIn('colour', stand)
        clip = quality.plan('Two-colour snap clip')['checks']
        self.assertTrue({'colour', 'fit', 'flex'} <= clip.keys())

    def test_replacement_snap_failure(self):
        for brief in ('Four teeth snapped under finger pressure', 'Broken tooth', 'Latch snapped'):
            plan = quality.plan(brief)
            prompt = plan['checks']['flex']['reference']
            for term in ('original', 'root', 'hook', 'width', 'thickness', 'axial'):
                self.assertIn(term, prompt)
            failure = plan['diagnostics']['fracture']
            self.assertIn('printed', failure['inspect'])
            self.assertIn('Hold repeat prints', failure['trial'])
        self.assertNotIn('fracture', quality.plan('Clip snapped into place')['diagnostics'])
        self.assertNotIn('reference', quality.plan('A flexible spring')['checks']['flex'])
        self.assertNotIn('reference', quality.EXTRA['flex'])

    def test_references_and_topics(self):
        result = quality.plan('Kotelo', list(quality.EXTRA))
        self.assertEqual(result['checks'].keys(), quality.BASE.keys() | quality.EXTRA.keys())
        for check in result['checks'].values():
            self.assertTrue(all(check.values()))
            self.assertTrue(set(check['sources']) <= result['sources'].keys())
        self.assertEqual(result['status'], 'advisory')
        for args in [('',), ('part', ['bad']), ('part', 'fit'), (None,)]:
            with self.assertRaises(ValueError):
                quality.plan(*args)

    def test_diagnostics(self):
        plan = quality.plan('Stringing, lifted corners, ringing, rough top, visible seam lost text, '
                            'rough underside, uneven gloss, too tight, cracked root')
        self.assertEqual(plan['diagnostics'].keys(), quality.DEFECTS.keys())
        for diagnostic in plan['diagnostics'].values():
            self.assertIn(diagnostic['source'], plan['sources'])
        self.assertFalse(quality.plan('A flat lid')['diagnostics'])

    def setUp(self):
        self.example = json.loads(EXAMPLE.read_text())
        self.a, self.b, self.c = self.example['candidates']

    def rank(self):
        return quality.compare(**self.example)

    def test_hard_checks_before_preferences(self):
        result = self.rank()
        self.assertEqual(result['preferred'], ['upright'])
        self.assertEqual(result['first_disadvantage'], {'side': 'front_support_contacts'})
        self.assertEqual(result['excluded'], {'inverted': ['opening_clear failed']})
        self.example['priorities'].reverse()
        self.assertEqual(self.rank()['preferred'], ['side'])
        self.a['metrics'] = self.b['metrics']
        self.assertEqual(self.rank()['preferred'], ['upright', 'side'])

    def test_unknowns(self):
        del self.a['checks']
        self.b['metrics']['minutes']['evidence'] = ' '
        result = self.rank()
        self.assertEqual(result['preferred'], [])
        self.assertEqual(len(result['excluded']), 3)
        self.assertIn('minutes lacks evidence', result['excluded']['side'])
        self.b['checks']['opening_clear']['value'] = 'pending'
        self.assertIn('opening_clear pending', self.rank()['excluded']['side'])

    def test_invalid_metrics(self):
        for value in [False, '0', -1, float('nan'), float('inf')]:
            self.a['metrics']['minutes']['value'] = value
            with self.assertRaises(ValueError):
                self.rank()

    def test_undeclared_failure(self):
        self.a['checks']['fit'] = {'value': 'fail', 'evidence': 'trial'}
        with self.assertRaises(ValueError):
            self.rank()

    def test_clients_agree(self):
        for name, args, cli in [('quality', {'brief': 'matte vase'}, 'matte vase'),
                                ('rank', self.example, str(EXAMPLE))]:
            response = client_bridge.reply(dict(id=1, method='tools/call',
                                                params=dict(name='dtp_' + name, arguments=args)))
            output = subprocess.check_output([sys.executable, '-m', 'dtp', name, cli])
            self.assertEqual(json.loads(output), json.loads(response['result']['content'][0]['text']))
