import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workflow
from dtp import design, profiles, mesh, quality
from dtp.intersections import contact
from dtp.vessel import Cup
from tests.test_mesh import binary, FACES, O,X,Y


class Planning(unittest.TestCase):
    def test_picture_replies(self):
        import base64
        import client_bridge
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'profile.example.json').write_text('{}')
            with patch.object(design,'ROOT',root),patch.object(workflow,'ROOT',root),patch.object(client_bridge,'ROOT',root):
                for name,idea in [('tray','three-pocket tray'),('cup','pen cup'),
                                  ('square-cup','square cup'),('faceplate','faceplate')]:
                    report,heading,image,key = client_bridge.call('dtp_design',dict(name=name,idea=idea))
                    guide = json.loads(report['text'])['measurement_guide']
                    self.assertEqual(guide['pattern'],name)
                    self.assertIn('millimetres.',heading['text'])
                    self.assertIn('### 1.',heading['text'])
                    self.assertEqual(key['text'].count('```text'),1)
                    self.assertTrue(key['text'].endswith('```text\n'+guide['reply']+'\n```'))
                    self.assertEqual(guide['labels'].keys(),guide['missing'].keys())
                    for letter,label in guide['labels'].items():
                        self.assertIn(f'| {letter} | {label} |',key['text'])
                    for file in ('brief.md','report.md'):
                        saved = (root/'jobs'/name/file).read_text()
                        self.assertIn('(measurements.png)\n\n'+key['text']+'\n\n',saved)
                    self.assertEqual(image['mimeType'],'image/png')
                    self.assertEqual(base64.b64decode(image['data']), (root/'jobs'/name/guide['image']).read_bytes())
                partial = design.run('partial',resume='faceplate',facts={'mounting_centres':80,'rear_clearance':24})
                self.assertEqual(partial['measurement_guide']['missing'],{'B':'shaft_diameter'})
                self.assertEqual(list(partial['measurement_guide']['labels']),list('ABC'))
                self.assertIn('gray circle',partial['measurement_guide']['labels']['B'])
                fallback = partial['next_step']['fallback']
                self.assertIn('A = 80 mm, C = 24 mm',fallback)
                self.assertTrue(fallback.endswith('```text\nB =\n```'))
                self.assertNotIn('options',partial['next_step']['questions'][0])
                held = design.run('held',resume='partial',facts={'shaft_diameter':10})
                self.assertIsNone(held['measurement_guide'])
                self.assertEqual(held['status'],'needs_input')
                tray = design.run('sized',resume='tray',facts={'length':120,'width':80,'side_min':35,'center_min':40})
                self.assertEqual(tray['measurement_guide']['reply'],'C =')
                limited = design.intake('Three-pocket tray to fit 120 x 80 mm side 35 mm')['measurement_guide']
                self.assertEqual(limited['known'],['A ≤ 120 mm','B ≤ 80 mm','D ≥ 35 mm'])
                self.assertEqual(limited['reply'],'C =\nE =')
                self.assertEqual(design.run('done',resume='sized',facts={'depth_min':39})['status'],'planned')

    def test_strategy(self):
        idea = 'Three-pocket tray 12 × 8 × 4 cm middle pocket needs 40 mm side 35 mm'
        record = design.intake(idea)
        self.assertEqual(record['requirements']['length']['mm'],120)
        self.assertEqual(design.strategy(record)['selected']['parameters']['wall'],2)
        self.assertEqual(design.strategy(design.intake(idea,{'wall':3}))['status'],'infeasible')
        for extra in (' removable dividers',' height 60 mm',' with a lid'):
            self.assertEqual(design.strategy(design.intake(idea+extra))['status'],'needs_input')
        self.assertEqual(design.strategy(design.intake(idea+' with 3 mm walls'))['status'],'infeasible')
        self.assertEqual(design.strategy(design.intake(idea+' 12 mm holes'))['status'],'needs_input')
        self.assertTrue(design.intake('faceplate')['questions'])
        self.assertTrue(design.intake('',photos=['reference'])['questions'])
        self.assertEqual(design.strategy(design.intake(idea+' removable dividers optional'))['status'],'planned')

    def test_phrasing(self):
        from dtp import benchmark
        counts,failures = benchmark.run(phrasing=True)
        self.assertEqual(failures,[])
        self.assertEqual(counts['passed'],16)
        for word in ('dividers I can take out','lift-out partitions','dividers that can be removed',
                     'dividers must be removable','I want to take the dividers out'):
            r = design.intake('Three-pocket tray 120x80x42 mm middle 40 mm side 35 mm '+word)
            self.assertIn('removable_dividers',r['intent']['required'])
            self.assertEqual(design.strategy(r)['status'],'needs_input')

    def test_bridge_intent_without_preview(self):
        import client_bridge
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'profile.example.json').write_text('{}')
            with patch.object(design,'ROOT',root),patch.object(workflow,'ROOT',root):
                result, = client_bridge.call('dtp_design',dict(name='trial',idea='pen cup 60 mm across 90 mm tall',
                                             intent={'interfaces':['shelf']}))
                self.assertEqual(json.loads(result['text'])['status'],'needs_input')
                self.assertIn('shelf',(root/'jobs/trial/brief.md').read_text())

    def test_explicit_intent(self):
        def plan(**intent):
            return design.strategy(design.intake('pen cup 60 mm across 90 mm tall',intent=intent))
        self.assertEqual(plan(prohibited=['square'])['selected']['parameters']['shape'],'round')
        for intent in [dict(interfaces=['shelf']),dict(required=['handle']),
                       dict(required=['round'],prohibited=['round']),dict(prohibited=['unknown'])]:
            self.assertEqual(plan(**intent)['status'],'needs_input')
        with self.assertRaises(ValueError):
            plan(required='text')
        self.assertEqual(plan(freedoms=['wall'])['status'],'planned')

    def test_cups(self):
        idea = 'pen cup span 60 mm depth 80 mm opening 55 mm'
        for preference,shape in [('', 'square'),(' lightweight','round')]:
            choice = design.strategy(design.intake(idea+preference))['selected']
            cup = Cup(**choice['parameters'])
            self.assertEqual(cup.inside,55)
            self.assertEqual(cup.shape,shape)
            self.assertEqual(cup.height,83)
            self.assertEqual(cup.script()['commands'][-1]['params']['operation'],'cut')
        self.assertEqual(design.strategy(design.intake(idea,{'wall':3}))['status'],'infeasible')
        for args in [(10,20,4,1),(60,40,2,40),(60,301,3,2)]:
            with self.assertRaises(ValueError):
                Cup('round',*args)

    def test_private_study(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'profile.example.json').write_text('{}')
            with patch.object(design,'ROOT',root),patch.object(workflow,'ROOT',root):
                result = design.run('test','three-pocket tray length 100 mm')
                self.assertEqual(result['status'],'needs_input')
                self.assertFalse(result['print_ready'])
                self.assertTrue((root/'jobs/test/requirements.json').exists())
                filled = design.run('next','width 70 mm height 50 mm side 25 mm center 40 mm',resume='test')
                self.assertEqual(filled['status'],'planned')
                with patch.object(design.redesign,'run') as build:
                    design.run('hold',resume='next',intent={'prohibited':['fixed dividers']})
                    held = design.run('again',resume='hold',build=True)
                    self.assertEqual(held['status'],'needs_input')
                    self.assertIn('fixed_dividers',held['intent']['prohibited'])
                    build.assert_not_called()
                (root/'jobs/test/brief.md').write_text('edits')
                with self.assertRaisesRegex(ValueError,'Reconcile'):
                    design.run('invalid',resume='test')
                with self.assertRaises(FileExistsError):
                    design.run('test','other')


class Contacts(unittest.TestCase):
    def test_pairs(self):
        face = (O,(4,0,0),(0,4,0))
        for b,kind in [
            (face[::-1],'duplicate'),((O,X,Y),'coplanar_overlap'),
            ((O,(4,0,0),(2,-1,0)),None),((O,(4,0,0),(1,1,0)),'coplanar_overlap'),
            ((O,(-2,1,0),(-1,0,0)),None),(((2,0,0),(2,-1,0),(3,-1,0)),'touch'),
            (((1,1,-1),(1,1,1),(5,5,0)),'crossing'),
            (((1,1,0),(1,1,1),(2,2,1)),'touch'),
            (((1,1,1),(1,2,1),(2,1,1)),None)]:
            self.assertEqual(contact(face,b),kind)
            self.assertEqual(contact(b,face),kind)

    def test_limits_and_closed_crossing(self):
        self.assertTrue(mesh.checked(binary(FACES))['volume_reliable'])
        self.assertFalse(mesh.checked(binary(FACES),0)['intersections']['complete'])
        ring = [(0,0,0),(4,4,0),(0,4,0),(3,0,0)]
        faces = [(a,ring[i-1],(2,2,-1)) for i,a in enumerate(ring)]
        faces += [(ring[i-1],a,(2,2,1)) for i,a in enumerate(ring)]
        self.assertFalse(mesh.topology(binary(faces))['errors'])
        self.assertIn('self-intersections',mesh.checked(binary(faces))['errors'])


class Profiles(unittest.TestCase):
    def test_claims(self):
        claim = dict(decision='width',value=.4,unit='mm',conditions={'printer':'A'},source='test',
                     edition='1',reviewed='2025-01-01',expires='2027-01-01')
        result = quality.guidance([claim,claim|dict(value=.5),claim|dict(expires='2025-12-01'),
                                   claim|dict(conditions={'printer':'B'})],{'printer':'A'},'2026-03-20')
        self.assertIn('width',result['conflicts'])
        self.assertFalse(result['applicable'])
        self.assertEqual(len(result['excluded']),2)

    def test_sync(self):
        settings = dict(printer_model='Bambu Lab P2S',printer_settings_id='machine',
                        nozzle_diameter=['0.4'],curr_bed_type='PEI',filament_settings_id=['fil'],
                        print_settings_id='fine')
        installed = {k:[v] for k,v in profiles.effective(settings).items()}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root/'local/profile.json'
            path.parent.mkdir()
            path.write_text('{"other":42}')
            self.assertFalse(profiles.sync(root,settings,installed)['matched'])
            self.assertEqual(path.read_text(),'{"other":42}')
            report = profiles.sync(root,settings,installed,True)
            self.assertTrue(report['changed'])
            self.assertEqual(json.loads(path.read_text())['other'],42)
            self.assertFalse(profiles.sync(root,settings,installed,True)['changed'])
            with self.assertRaises(ValueError):
                profiles.sync(root,settings,installed|{'plate':[]},True)
            self.assertFalse(profiles.sync(root,settings|{'nozzle_diameter':['0.6']},installed)['matched'])
