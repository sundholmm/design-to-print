import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import workflow
from dtp import quality
from dtp.toolpaths import parse
from tests.test_mesh import binary
from tests.test_screen import box
from tests.fixtures import partitioned_box
from tests.test_experiment import SAMPLE

try:
    from dtp import layers,screen
    import shapely as geo
except ModuleNotFoundError as e:
    if e.name not in ('numpy','PIL','shapely'):
        raise
    layers = None


@unittest.skipUnless(layers,'preview environment')
class LayerTests(unittest.TestCase):
    def test_reversed_bed_face(self):
        # Trace the rim and both partitions against the intended solid bottom.
        code = '''; total layer number: 1
G90
M83
; Z_HEIGHT: 0.2
; FEATURE: Outer wall
; LINE_WIDTH: 3
G1 X1.5 Y1.5
G1 X118.5 E1
G1 Y78.5 E1
G1 X1.5 E1
G1 Y1.5 E1
G1 X41
G1 Y78.5 E1
G1 X79
G1 Y1.5 E1
'''
        stack,_ = parse(code,(0,0),review=True)
        row,target = layers.review_layer(stack,0,layers.triangles(partitioned_box(35)),(0,0),.05)
        self.assertTrue(row['face_distinct'])
        self.assertGreater(row['difference']['missing_mm2'],7900)
        self.assertLess(row['opposite_face_difference']['missing_mm2'],3)
        self.assertEqual(target.area,9600)

    def test_spans(self):
        layer = parse(SAMPLE.replace('Outer wall','Bridge'),(0,0),review=True)[0][0]
        left = geo.box(10,20,12,22)
        right = geo.box(10,24,12,26)
        for below,expected in [(left,'one_end'),(left.union(right),'two_ends'),(right,'one_end')]:
            span, = layers.spans(layer,below,0)
            self.assertEqual(span['kind'],expected)
            self.assertEqual(span['line'],8)
        self.assertEqual(span['direction_deg'],90)
        self.assertEqual(list(layers.spans(layer,geo.box(10,20,12,26),0)),[])
        with self.assertRaises(ValueError):
            parse(SAMPLE.replace('G1 X11 Y25','G3 X11 Y25'),(0,0),review=True)

    def test_thin_probe(self):
        target = geo.box(1,0,1.2,2).union(geo.box(2,0,3,2))
        rows = layers.probes(target,geo.box(2,0,3,2),dict(probes=[
            dict(name='fins',line_mm=[[0,1],[4,1]],layer=3)]),3)
        self.assertAlmostEqual(sum(r['missing_mm'] for r in rows),.2)
        self.assertAlmostEqual(sum(r['covered_mm'] for r in rows),1)

    def test_regions(self):
        code = SAMPLE.replace('G1 X11 Y25 E0.3','T2\nG1 X11 Y25 E0.3\n; FEATURE: Support interface\nG1 X13 E1')
        parsed,_ = parse(code,(0,0),review=True)
        row,target = layers.review_layer(parsed,0,layers.triangles(binary(box())),(10,20),0)
        self.assertGreater(row['support_mm2'],0)
        self.assertGreater(row['difference']['missing_mm2'],0)
        self.assertEqual(row['paths'][0]['tool'],2)
        self.assertEqual(row['moves'][0]['kind'],'travel')
        report = dict(layers=[row],pending=[])
        features = dict(symptom='missing letters',regions=[
            dict(name=kind,kind=kind,layer=1,bounds_mm=bounds,tool=2)
            for kind,bounds in [('detail',[16,26,17,27]),('show',[10,20,12,22]),
                                ('colour',[10,20,12,22]),('pocket',[12,24,14,26]),
                                ('slide',[10,20,12,22]),('seat',[10,20,12,22])]])
        r = quality.layer_review(report,features,{})
        self.assertIn('lost_text',r['hypotheses'])
        self.assertEqual([o['status'] for o in r['observations']],['review','review','observed','review','review','review'])
        # Faces that slide or seat flat are held to the same seam and support cues as a show face.
        self.assertEqual(r['observations'][4]['issues'],r['observations'][1]['issues'])

    def test_matched_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports = []
            for name in ('one','two'):
                root = Path(tmp)/name
                out = root/'analysis'
                out.mkdir(parents=True)
                files = {}
                for key in ('model.stl',name+'.3mf',name+'.gcode.3mf','inspection.json'):
                    (root/key).write_bytes(b'fixture')
                    files[key] = workflow.digest(root/key)
                (out/'layer-1.png').write_bytes(b'image')
                entry = dict(job=name,method='layers-v1',files=files,translation_mm=[0,0],allowance_mm=0,
                             profile=dict(fields={k:dict(values=dict(saved='test')) for k in layers.profiles.FIELDS}),
                             artifacts={'layer-1.png':workflow.digest(out/'layer-1.png')},
                             layers=[dict(layer=1,section_mm=.1,support_mm2=1,paths=[])],pending=[])
                path = out/'layers.json'
                path.write_text(json.dumps(entry))
                reports.append(path)
            self.assertEqual(layers.compare(reports)['preferred'],['one','two'])
            path.write_text(json.dumps(entry|dict(pending=['conflict'])))
            self.assertEqual(layers.compare(reports)['preferred'],['one'])
            (root/'model.stl').write_bytes(b'edited')
            with self.assertRaises(ValueError):
                layers.compare(reports)

    def test_plate_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'profile.example.json').write_text('{}')
            job = root/'jobs/test'
            with patch.object(screen,'ROOT',root),patch.object(layers,'ROOT',root),patch.object(workflow,'ROOT',root):
                workflow.init(job)
                (job/'model.stl').write_bytes(binary(box(10,10,.4)))
                sliced = job/'test.gcode.3mf'
                for f in [job/'test.3mf',sliced]:
                    with zipfile.ZipFile(f,'w') as archive:
                        archive.writestr('Metadata/project_settings.config','{}')
                        if f==sliced:
                            archive.writestr('Metadata/plate_1.gcode','wrong')
                            archive.writestr('Metadata/plate_2.gcode',SAMPLE)
                with self.assertRaises(ValueError):
                    layers.run('test',1,[2],[10,20],.05)
                out = layers.run('test',2,[2],[10,20],.05)
                path = out/'layers.json'
                report = json.loads(path.read_text())
                self.assertEqual(report['layers'][1]['paths'][0]['b'],[12,25])
                review = json.loads((job/'review.json').read_text())
                review.update(revision='test',plate=2,sha256=workflow.digest(sliced),sliced_file=sliced.name,
                              layer_report=dict(file=str(path.relative_to(job)),sha256=workflow.digest(path)))
                def errors(plate):
                    (job/'review.json').write_text(json.dumps(review|dict(plate=plate)))
                    return workflow.check(job)
                self.assertIn('unresolved layer review',errors(2))
                stale = 'missing, mismatched or changed layer evidence'
                self.assertIn(stale,errors(1))
                (out/'layer-2.png').unlink()
                self.assertIn(stale,errors(2))


@unittest.skipUnless(layers,'preview environment')
class CompensationTests(unittest.TestCase):
    def test_corner_model_preserves_internal_voids(self):
        from dtp.toolpaths import Layer
        bed = geo.box(0,0,10,5)
        settings = dict(elefant_foot_compensation='0.15',initial_layer_line_width='0.5')
        outline = list(geo.box(.4,.4,9.6,4.6).exterior.coords)
        layer = Layer(.2,[(a,b,.5,'Outer wall') for a,b in zip(outline,outline[1:])])
        def measure():
            return layers.rectangular_base(bed,layer,settings,.05)['residual']['missing_mm2']
        self.assertGreater(measure(),20)
        layer.segments.extend([((.4,y/10),(9.6,y/10),.5,'Bottom surface') for y in range(8,46,4)])
        self.assertAlmostEqual(measure(),0)
        self.assertGreater(layers.differences(bed,layers.paths(layer,layers.MODEL),.05)['missing_mm2'],2)
        self.assertIsNone(layers.rectangular_base(bed,layer,{},.05))
        self.assertIsNone(layers.rectangular_base(bed-geo.box(2,2,3,3),layer,settings,.05))
