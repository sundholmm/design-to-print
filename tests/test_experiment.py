from pathlib import Path
import tempfile
import unittest
import zipfile

from dtp.studio import archive, variants, validate, WIDTHS, check_receipt
from dtp.toolpaths import parse, crossings

SAMPLE = """; total layer number: 2
G90
M83
G1 X11 Y21 E0.5
; Z_HEIGHT: 0.2
; FEATURE: Outer wall
; LINE_WIDTH: 0.30292
G1 X11 Y25 E0.3
G1 X12 Y21
; Z_HEIGHT: 0.4
G1 X12 Y25 E0.3
; FEATURE: Custom
G1 X80 Y90 E1
T65535
"""


class StudioTests(unittest.TestCase):
    def test_modal_paths(self):
        layers, end = parse(SAMPLE,(10,20))
        self.assertEqual(len(layers),2)
        self.assertEqual(end['command_lines'],[14])
        self.assertTrue(end['after_model'])
        self.assertEqual([len(l.segments) for l in layers],[1,1])
        self.assertEqual(list(crossings(layers[1].segments,3)),[(2,.30292,'Outer wall')])

    def test_reject_ambiguous_paths(self):
        for old,new in [('M83','M82'),('G90','G91'),('G1 X11 Y25','G2 X11 Y25'),
                        ('number: 2','number: 3'),('E0.3','E-0.3'),('0.30292','nan')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                parse(SAMPLE.replace(old,new),(0,0))

    def test_grid(self):
        grid = list(variants([.42,.32],[.2],[85,75,65],['classic','arachne']))
        self.assertEqual(len(grid),8)
        self.assertEqual(sum('min_bead_width' in v for v in grid),6)
        self.assertTrue(all(v[key]==v['line_width'] for v in grid for key in WIDTHS))
        with self.assertRaises(ValueError):
            list(variants([.42],[.2],[101],['arachne']))

    def test_profile(self):
        p = dict(printer='P2S',machine_preset='Bambu Lab P2S 0.4 nozzle',process_preset='p',nozzle_mm=.4,
                 plate='PEI',filament_preset='f')
        s = dict(printer_model='Bambu Lab P2S',printer_settings_id='Bambu Lab P2S 0.4 nozzle',print_settings_id='p',nozzle_diameter=['0.4'],
                 curr_bed_type='PEI',filament_settings_id=['f'],wall_generator='classic',
                 **dict.fromkeys(WIDTHS,'0.42'))
        validate(s,p)
        for k in ('printer','nozzle_mm','plate','filament_preset','process_preset','machine_preset'):
            with self.assertRaises(ValueError):
                validate(s,p|{k:'wrong'})

    def test_inspection_is_bound_to_plate_and_digest(self):
        profile = dict(printer='P2S', nozzle_mm=.4, plate='Textured PEI Plate')
        receipt = dict(selection=dict(plate_index=0,bambu_model='p2s',nozzle_diameters=[.4],bed_type='textured_plate'),
                       inspection=dict(model='p2s',nozzleDiameters=[.4],bedType='textured_plate',
                                       plateInternalPath='Metadata/plate_1.gcode',sha256='good'),
                       artifact=dict(sha256='good'),preview=dict(plate_index=0,artifact_sha256='good'))
        check_receipt(receipt,'good',profile)
        with self.assertRaises(ValueError):
            check_receipt(receipt,'stale',profile)
        for key, wrong in [('model','other'),('bedType','cool_plate'),('nozzleDiameters',[.2])]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_receipt(receipt | {'inspection':receipt['inspection'] | {key:wrong}},'good',profile)
        receipt['preview']['plate_index'] = 1
        with self.assertRaises(ValueError):
            check_receipt(receipt,'good',profile)

    def test_reject_sliced_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'test.3mf'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('Metadata/plate_1.gcode',SAMPLE)
            with self.assertRaises(ValueError):
                archive(path,False)

    def test_prediction_against_crossings(self):
        try:
            from dtp.experiment import measure
        except ModuleNotFoundError as e:
            if e.name not in ('shapely','PIL','numpy'):
                raise
            self.skipTest('Optional visual dependencies')
        data = (Path(__file__).resolve().parents[1]/'examples/detail/model.stl').read_bytes()
        row = dict(width=.42,warnings=[])
        settings = {'initial_layer_line_width':.42,'machine_end_gcode':SAMPLE}
        # Only the thinnest fin has a centreline on both layers.
        metrics,_ = measure(row,data,settings,(10,20,0),SAMPLE.replace('X12','X11'),[3.5],{})
        self.assertEqual(row['predicted_indices'],[6,7,8,9])
        self.assertEqual(row['retained_indices'],[1])
        self.assertAlmostEqual(row['first_error_pct'],51.46,places=2)
        self.assertEqual(len(metrics),2)

    def test_project_matches_translated_mesh_only(self):
        from dtp.mesh import FACET
        from dtp.studio import geometry
        data = bytes(80) + (1).to_bytes(4, 'little') + FACET.pack(
            0,0,1, 0,0,0, 1,0,0, 0,1,0, 0)
        files = {
            'Metadata/model_settings.config': b'<config><plate><model_instance/></plate></config>',
            '3D/3dmodel.model': b"""<model xmlns:p="urn:parts">
                <item transform="1 0 0 0 1 0 0 0 1 10 20 0"/>
                <component p:path="/obj" transform="1 0 0 0 1 0 0 0 1 -2 0 0"/>
                </model>""",
            'obj': b"""<model><vertex x="2" y="0" z="0"/><vertex x="3" y="0" z="0"/>
                <vertex x="2" y="1" z="0"/><triangle v1="1" v2="2" v3="0"/></model>"""
        }
        self.assertEqual(geometry(files,data),(10,20,0))
        for key, old, new in [
            ('obj', b'x="3"', b'x="3.01"'),
            ('obj', b'v2="2" v3="0"', b'v2="0" v3="2"'),
            ('3D/3dmodel.model', b'10 20 0', b'10 20 1'),
            ('3D/3dmodel.model', b'1 0 0', b'2 0 0'),
            ('Metadata/model_settings.config', b'</plate>', b'<model_instance/></plate>'),
        ]:
            with self.subTest(change=new), self.assertRaises(ValueError):
                geometry(files | {key:files[key].replace(old,new)}, data)
