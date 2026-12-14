import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import client_bridge
import workflow
from dtp import choices, drying, engineering, local, path_view, studio

try:
    from dtp import mixed, layers, reference
except ModuleNotFoundError as e:
    if e.name not in ('numpy','PIL','shapely'):
        raise
    mixed = None


class Offline(unittest.TestCase):
    def test_bridge_offline(self):
        names = {t['name'] for t in client_bridge.TOOLS}
        self.assertTrue({'dtp_mixed_plate','dtp_replay_plate','dtp_reference',
                         'dtp_engineering','dtp_path_view','dtp_drying','dtp_choices'}<=names)
        # Part-specific tools stay out of the generic core.
        self.assertFalse({'dtp_design','dtp_redesign','dtp_repair','dtp_patterns','dtp_forms','dtp_benchmark'}&names)
        with patch.object(client_bridge,'offline_review') as call:
            client_bridge.call('dtp_mixed_plate',dict(name='p',objects={'a':{},'b':{}},prepare_only=True))
            self.assertIn('--prepare-only',call.call_args.args[0])
            client_bridge.call('dtp_replay_plate',dict(name='p'))
            self.assertIn('--replay',call.call_args.args[0])
        with self.assertRaises(ValueError):
            client_bridge.call('dtp_engineering',dict(action='fit',inputs={'root':'outside'}))

    def test_graphics_guard(self):
        with patch.object(studio.sys,'platform','darwin'), patch.dict(studio.os.environ,{'CODEX_SANDBOX':'seatbelt'}), \
                patch.object(studio.subprocess,'run') as launch:
            with self.assertRaisesRegex(ValueError,'No Studio process started'):
                studio.slice_project(None,{}, {})
            launch.assert_not_called()
            studio.os.environ.pop('CODEX_SANDBOX')
            studio.require_graphics()

    def test_handoff(self):
        init = client_bridge.reply(dict(id=1,method='initialize'))
        self.assertIn('native choice',init['result']['instructions'])
        self.assertIn('wait indefinitely', init['result']['instructions'])
        self.assertIn('Never finalize the turn', init['result']['instructions'])
        self.assertIn('printing, installation and use', init['result']['instructions'])
        for stage in choices.PROMPTS:
            data = json.loads(client_bridge.call('dtp_choices',dict(stage=stage))[0]['text'])
            self.assertFalse(data['authorization'])
            self.assertIn(data['questions'][0]['options'][0],data['fallback'])

    @patch.object(drying,"recipes",return_value={})
    def test_ams(self,_recipes):
        known = dict(grade='Synthetic PLA',family='PLA',spool_max_c=60,
                     recipe=dict(c=50,hours=6,source='test only'))
        slots = [known,None,None,None]
        state = dict(idle=True,drying=False,power_ready=True,vents_clear=True)
        for rh in [0,33,100]:
            result = drying.plan(slots,1,rh_percent=rh,**state)
            self.assertEqual(result['action'],'review_recipe')
            self.assertEqual(result['dryness'],'unknown')
        for change in [dict(idle=False),dict(power_ready=None),dict(drying=True),dict(vents_clear=False)]:
            self.assertIsNone(drying.plan(slots,1,**(state|change))['proposed_cycle'])
        slots[1] = dict(family='ABS')
        self.assertEqual(drying.plan(slots,1,**state)['separate_slots'],[2])
        result = drying.plan(slots,2,rh_percent=33,air_c=23.9,**state)
        self.assertEqual(result['slots'][1]['support'],'partial_only')
        self.assertIsNone(result['proposed_cycle'])
        for change in [dict(family='TPU'),dict(spool_max_c=40),dict(grade=''),
                       dict(recipe=dict(c=70,hours=5,source='test'))]:
            self.assertIsNone(drying.plan([known|change,None,None,None],1,**state)['proposed_cycle'])
        for bad in [dict(slots=[],target=1),dict(slots=slots,target=3),dict(slots=slots,target=1,rh_percent=-1)]:
            with self.assertRaises(ValueError):
                drying.plan(**bad)

    def test_catalog(self):
        recipe = dict(c=53,hours=5,source='synthetic fixture')
        spool = dict(family='PLA',grade='test',spool_max_c=55)
        with patch.object(drying,'recipes',return_value={'test':dict(family='PLA',recipe=recipe)}):
            def check(item):
                return drying.plan([item,None,None,None],1,idle=True,drying=False,power_ready=True,vents_clear=True)
            self.assertEqual(check(spool)['proposed_cycle'],recipe)
            self.assertIsNone(check(spool|dict(family='PETG'))['proposed_cycle'])
            self.assertIsNone(check(spool|dict(recipe=recipe|dict(hours=3)))['proposed_cycle'])

    def test_cost_and_load(self):
        b = engineering.beam(100,10,10,10,2000)
        self.assertAlmostEqual(b['nominal_mpa'],6)
        self.assertAlmostEqual(b['tip_mm'],2)
        self.assertFalse(b['strength_verified'])
        with self.assertRaises(ValueError):
            engineering.beam(10,10,10,10,2000)
        part = dict(time='1h 30m 0s',mass_g='50')
        a = dict(name='a',plates=[part],constraints_met=True)
        rows = [a,a|dict(name='b',plates=[part,part]),a|dict(name='c',constraints_met=False)]
        result = engineering.compare(rows,20,2)
        self.assertEqual(result['preferred'],['a'])
        self.assertEqual(result['options'][0]['cost'],4)

    def test_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'local').mkdir()
            (root/'jobs/a').mkdir(parents=True)
            (root/'jobs/a/review.json').write_text('{}')
            (root/'local/profile.json').write_text(json.dumps({k:.4 if k=='nozzle_mm' else 'test' for k in local.FIELDS}))
            local.history(root,('a','tab','in_plane',2,2.2))
            local.history(root,('a','tab','across_layers',2,3))
            opening = dict(feature='slot',orientation='across_layers',nominal_mm=2.2,tolerance_mm=.05)
            insert = dict(feature='tab',orientation='in_plane',nominal_mm=2,tolerance_mm=.05)
            result = engineering.fit(opening,insert,root=root)
            self.assertAlmostEqual(result['total_gap_mm'][0],-.05)
            self.assertEqual(result['insert']['observations'],[1])

    def test_view(self):
        row = dict(layer=1,z_mm=.2,paths=[dict(a=[0,0],b=[1,1],width_mm=.4,start=True,
                                              group='</script>',role='Outer wall')])
        html = path_view.render(dict(job='x',files={'x.gcode.3mf':'a'*64},layers=[row]))
        self.assertEqual(html.count('</script>'),1)
        self.assertIn('a'*64,html)


@unittest.skipUnless(mixed,'preview environment')
class Preview(unittest.TestCase):
    def test_overlay(self):
        from tests.test_mesh import binary
        from tests.test_screen import box
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'profile.example.json').write_text('{}')
            src = root/'jobs'/'ref'
            src.mkdir(parents=True)
            Image.new('RGB',(101,101)).save(src/'plane.png')
            (src/'model.stl').write_bytes(binary(box()))
            (src/'plane.json').write_text(json.dumps(dict(photo='plane.png',size_mm=[20,20],
                corners_px=[[0,0],[100,0],[100,100],[0,100]],features=dict(height=[[20,50],[70,50]]),
                origin_mm=[5,15],section_mm=5)))
            with patch.object(reference,'ROOT',root),patch.object(workflow,'ROOT',root):
                result = reference.run('new','ref')
            self.assertEqual(result['height']['value'],10)
            self.assertIn('#00facc',(root/'jobs/new/overlay.svg').read_text())

    def test_plane(self):
        size = [120,60]
        corners = [[10,10],[200,5],[240,150],[0,120]]
        matrix = reference.calibration(corners,size)
        projected = [reference.project(matrix,p) for p in [(10,20),(40,60)]]
        self.assertEqual(reference.measure(matrix,dict(length=projected),size)['length']['value'],50)
        with self.assertRaises(ValueError):
            reference.calibration(corners[::-1],size)
        with self.assertRaises(ValueError):
            reference.measure(matrix,dict(length=[[400,400],[100,100]]),size)

    def test_diagnostics(self):
        line = '[error] [GCodeProcessor.cpp:6045 process_T] Invalid T command (T65535).'
        terminal = dict(after_model=True,matches_project_window=True)
        self.assertEqual(layers.studio_diagnostics(line,terminal,False)['other_lines'],[1])
        result = layers.studio_diagnostics(line+'\n[warning] other',terminal,True)
        self.assertEqual(result,dict(end_program_lines=[1],other_lines=[2]))

    def test_plate(self):
        for invalid in [dict(nozzle_diameter=1),dict(layer_height=.7),dict(wall_loops=0),
                        dict(initial_layer_print_height=.1),dict(filament_type='ABS')]:
            with self.assertRaises(ValueError):
                mixed.overrides(invalid,.4)
        self.assertEqual(mixed.overrides(dict(layer_height=.12,wall_loops=3),.4)['wall_loops'],'3')
        items = [dict(size=[40,30,10]) for _ in range(11)]
        settings = dict(printable_area=['0x0','256x0','256x256','0x256'],printable_height=256)
        mixed.arrange(items,settings)
        for i,p in enumerate(items):
            for q in items[:i]:
                self.assertTrue(abs(p['xy'][0]-q['xy'][0])>=50 or abs(p['xy'][1]-q['xy'][1])>=40)
        with self.assertRaises(ValueError):
            mixed.arrange(items,settings|dict(bed_exclude_area=['1x1']))

    def test_mixed_layer_detection(self):
        from dtp.toolpaths import Layer
        from tests.test_mesh import binary
        from tests.test_screen import box
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp)
            (job/'a.stl').write_bytes(binary(box()))
            p = dict(name='a',xy=[0,0],origin=[0,0],size=[10,10,.32],
                     overrides={'layer_height':'.12','wall_loops':'1'})
            settings = dict(initial_layer_print_height='.2',ironing_type='no ironing',nozzle_diameter=['0.4'])
            stack = [Layer(z,[((x,0),(x,10),.4,'Outer wall') for x in (.2,9.8)],
                           [dict(object='15')]*2) for z in (.2,.32)]
            mixed.inspect_paths(stack,[p],settings,job)
            self.assertTrue(p['wall_count_supported'])
            for change in [dict(layer_height='.2'),dict(ironing_type='top')]:
                with self.assertRaises(ValueError):
                    mixed.inspect_paths(stack,[p|dict(overrides=p['overrides']|change)],settings,job)
            stack[0].annotations[0] = dict(object='18')
            with self.assertRaises(ValueError):
                mixed.inspect_paths(stack,[p],settings,job)
