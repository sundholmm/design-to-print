import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workflow
from dtp import demo, design, slot, studio
from dtp.toolpaths import parse
from tests.test_experiment import SAMPLE
from tests.test_mesh import binary, FACES
from tests.test_repair import template, repair


class StudioRegression(unittest.TestCase):
    def test_hop_without_deposition(self):
        hop = 'G17\nG3 Z.6 I-1.061 J-.596 P1  F60000'
        code = SAMPLE.replace('Outer wall','Floating vertical shell').replace(
            'G1 X11 Y25',hop+'\nG1 X11 Y25')
        layers,_ = parse(code,(0,0),review=True)
        self.assertEqual(layers[0].segments[0][:2],((11,21),(11,25)))
        self.assertEqual(layers[0].moves[-1]['kind'],'travel')
        for change in [' X10',' E1',' Z1',' G91']:
            with self.assertRaises(ValueError):
                parse(code.replace(hop,hop+change),(0,0),review=True)

    def test_recentred_vertices(self):
        data = binary([tuple((x if x else i*1e-16,y,z) for i,(x,y,z) in enumerate(face))
                       for face in FACES])
        files = template(data)
        self.assertEqual(studio.geometry(files,data),(10,10,0))
        with self.assertRaises(ValueError):
            studio.geometry(files|{'obj.model':files['obj.model'].replace(b'-59.0',b'-58.0')},data)

    def test_annotated_reference_and_incomplete_assembly(self):
        facts = dict(height=dict(value=4.2,unit='cm',source='annotated side view',confidence='measured'))
        idea = 'Three compartment organiser maximum 120 by 80 mm centre 40 mm side pockets need 35 mm'
        record = design.intake(idea,facts,['side.png'])
        self.assertEqual(record['requirements']['length']['relation'],'maximum')
        self.assertEqual(record['requirements']['height']['source'],'annotated side view')
        self.assertEqual(design.strategy(record)['selected']['parameters']['height'],42)
        for text in [' that slides into rails',' with a hinged top',' that fits over a base']:
            self.assertTrue(design.intake(idea+text,facts)['questions'])
        with self.assertRaises(ValueError):
            design.intake(idea,dict(height=facts['height']|dict(source='')))

    def test_cup_extremes(self):
        for span in (7,300):
            record = design.intake(f'cup span {span} mm height 300 mm wall 1 mm')
            self.assertEqual(design.strategy(record)['status'],'planned')
        plan = design.strategy(design.intake('pen cup span 60 mm opening 55.001 mm height 80 mm'))
        self.assertEqual(plan['selected']['parameters']['wall'],2.499)


class GuideTests(unittest.TestCase):
    @unittest.skipUnless(repair,'preview environment')
    def test_tighter_edge_and_interrupted_face(self):
        from shapely import box
        a,b = box(0,0,8.7,12),box(11.2,0,20,12)
        self.assertEqual(slot.guide_clearance(a.union(b)),.2)
        for bad in [a.union(b).difference(box(8,3,9,4)),box(0,0,20,12)]:
            with self.assertRaises(ValueError):
                slot.guide_clearance(bad)

    def test_correction(self):
        self.assertEqual(slot.offsets(.02),[.08,.18,.28])
        for bad in (.051,-.1,float('nan')):
            with self.assertRaises(ValueError):
                slot.offsets(bad)
        self.assertEqual(slot.fixture(False,.2)[1]['volumes'],[2880,2592])
        self.assertEqual(slot.fixture(True,0)[1]['size'],[16,12,2])

    @unittest.skipUnless(repair and Path(demo.SOLIDCRAFT).is_file(),'SolidCraft and previews')
    def test_native_sweep(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'profile.example.json').write_text('{}')
            with patch.object(slot,'ROOT',root),patch.object(workflow,'ROOT',root):
                job = slot.build('guide',gap=.2)
                rows = json.loads((job/'measurements.json').read_text())
                for step,expected in [('model',2.4),('trial',2.6),('restored',2.4)]:
                    self.assertAlmostEqual(rows[step]['slot_mm'],expected,places=5)
                self.assertEqual(json.loads((job/'review.json').read_text())['fit_plan']['kind'],'coupon')


class InheritedMachine(unittest.TestCase):
    def test_included_programs_and_cycle(self):
        from dtp import profiles
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root/'catalog'
            folder.mkdir()
            rows = dict(base=dict(printable_area=['bed']),start=dict(machine_start_gcode='start'),
                        printer=dict(inherits='base',include=['start'],machine_end_gcode='end',
                                     instantiation='true',nozzle_diameter=['0.4'],printer_model='P2S'))
            catalog = root/'catalog.json'
            catalog.write_text(json.dumps(dict(version='1',filament_list=[],process_list=[],
                machine_list=[dict(name=k,sub_path=k) for k in rows])))
            for k,v in rows.items():
                (folder/k).write_text(json.dumps(v|dict(name=k)))
            profile = dict(machine_preset='printer')
            installed = profiles.discover(profile,catalog)
            self.assertEqual(len(installed['machine_evidence']),3)
            (folder/'start').write_text(json.dumps(dict(name='start',inherits='printer')))
            self.assertEqual(profiles.discover(profile,catalog)['machine_preset'],[])
