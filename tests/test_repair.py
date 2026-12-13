"""Synthetic archives only. No installed printer, Studio or CAD required."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import json
import zipfile

import workflow
from dtp import redesign,profiles,studio,mesh,demo
from dtp.organizer import DividerBrief,measure
from tests.test_redesign import tray

try:
    from dtp import dividers,repair,layers,screen
except ModuleNotFoundError as e:
    if e.name not in ('numpy','PIL','shapely'):
        raise
    repair = None


PROFILE = dict(printer='Test',machine_preset='Machine',nozzle_mm=.4,
               plate='Surface',filament_preset='Material',process_preset='Process')
SETTINGS = dict(printable_area=['0x0','200x0','200x200','0x200'],
                machine_start_gcode='start',machine_end_gcode='end',printer_model='Test',printer_settings_id='Machine',nozzle_diameter=['0.4'],
                curr_bed_type='Surface',filament_settings_id=['Material'],print_settings_id='Process',
                wall_generator='classic',layer_height='1',initial_layer_print_height='1',
                outer_wall_line_width='0.4',enable_support='0')


def template(data):
    ids,faces = {},[]
    for row in mesh.FACET.iter_unpack(memoryview(data)[84:]):
        a,b,c = [ids.setdefault(row[i:i+3],len(ids)) for i in (3,6,9)]
        faces.append(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>')
    vertices = ''.join(f'<vertex x="{x-60}" y="{y-40}" z="{z-21}"/>' for x,y,z in ids)
    return {
        studio.SETTINGS:json.dumps(SETTINGS).encode(),
        'Metadata/model_settings.config': b'<config><plate><model_instance/></plate></config>',
        '3D/3dmodel.model': b"""<model xmlns:p="urn:parts">
            <item transform="1 0 0 0 1 0 0 0 1 70 50 21"/>
            <component p:path="/obj.model" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>
            </model>""",
        'obj.model': ('<model><mesh><vertices>'+vertices+'</vertices><triangles>'+
                      ''.join(faces)+'</triangles></mesh></model>').encode()}


def save(path,files):
    with zipfile.ZipFile(path,'x') as out:
        for name,value in files.items():
            out.writestr(name,value)


def commands(divider,missing=()):
    code = ['; BambuStudio synthetic','; total layer number: 42','G90','M83',
            '; FEATURE: Outer wall','; LINE_WIDTH: 0.4']
    for number in range(1,43):
        code.append(f'; Z_HEIGHT: {number}')
        if number==1:
            for j in range(200):
                code.extend([f'G1 X10 Y{10.2+j*.4:g}','G1 X130 E1'])
        else:
            for y in (10.2,89.8):
                code.extend([f'G1 X10.2 Y{y}','G1 X129.8 E1'])
            for i,x in enumerate([10.2,52.5-divider/2,87.5+divider/2,129.8]):
                if number>4 and (number,i) in missing:
                    continue
                code.extend([f'G1 X{x} Y10.2','G1 Y89.8 E1'])
    code.extend(f'; {k} = {v}' for k,v in SETTINGS.items())
    return '\n'.join(code)+'\n'


def fake_build(job,brief,center):
    data = tray(center,brief.partition)
    (job/'model.stl').write_bytes(data)
    redesign.write(job/'model.json',brief.script(center))
    for key in ('model.sc','model.step','model-expected.json','model-stages.json','trial.json',
                'trial.stl','restored.stl','front.png','right.png','top.png','iso.png'):
        (job/key).write_bytes(b'fixture')
    obs = measure(data,brief,center) | dict(cad_cut_mm=brief.layout(center))
    redesign.write(job/'measurements.json',obs)
    return obs


def fake_slice(job,files,settings,missing):
    save(job/(job.name+'.3mf'),files)
    # Measure the submitted project, independently of the requested candidate.
    xml = studio.ET.fromstring(files['obj.model'])
    import numpy as np
    from dtp.support import cut
    vertices = np.array([[float(v.get(k)) for k in 'xyz'] for v in xml.findall('.//vertex')])
    faces = [[int(t.get(k)) for k in ('v1','v2','v3')] for t in xml.findall('.//triangle')]
    openings = sorted(ring.bounds for ring in cut(vertices[faces],3.75).interiors)
    divider = round(openings[1][0]-openings[0][2],3)
    if missing is None:
        missing = [(n,i) for n in range(5,43) for i in (1,2)] if divider<.4 else []
    save(job/(job.name+'.gcode.3mf'),files|{studio.PLATE:commands(divider,missing)})
    redesign.write(job/'result.json',dict(return_code=0,sliced_plates=[dict(id=1,warning_message='')]))


@unittest.skipUnless(repair,'preview environment')
class FeedbackTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.jobs = root/'jobs'
        (root/'profile.example.json').write_text(json.dumps(PROFILE))
        for module in (workflow,redesign,repair,layers,screen):
            self.enterContext(patch.object(module,'ROOT',root))
        self.enterContext(patch.object(profiles,'discover',return_value={k:[v] for k,v in PROFILE.items()} |
                                      dict(machine_evidence=profiles.machine_evidence(SETTINGS))))
        if self._testMethodName!='test_native':
            self.enterContext(patch.object(redesign,'capture'))
            self.enterContext(patch.object(redesign,'build',fake_build))
        seed = redesign.run('seed',DividerBrief(divider=.2),35)
        self.source = self.jobs/seed['selected']
        self.project = self.source/'seed-r1.3mf'
        save(self.project,template((self.source/'model.stl').read_bytes()))
        self.defects = [[(6,1),(8,2)],[]]
        def slice_job(job,files,settings):
            fake_slice(job,files,settings,self.defects.pop(0))
        self.slice = self.enterContext(patch.object(studio,'slice_project',side_effect=slice_job))

    @unittest.skipUnless(Path(demo.SOLIDCRAFT).is_file(),'SolidCraft CLI unavailable')
    def test_native(self):
        self.defects = [None,None]
        r = repair.run('native','seed-r1',.8)
        self.assertEqual(r['status'],'paths_recovered',r)
        self.assertEqual(len(r['attempts'][0]['missing']),76)
        obs = repair.read(self.jobs/r['selected']/'measurements.json')
        self.assertAlmostEqual(obs['walls_mm'][1],.4,places=4)
        self.assertAlmostEqual(obs['walls_mm'][0],3)
        self.assertAlmostEqual(obs['openings_mm'][1],35)

    def test_recover(self):
        original = {f.name:workflow.digest(f) for f in self.source.iterdir()}
        r = repair.run('study','seed-r1',.8)
        self.assertEqual(r['status'],'paths_recovered',r)
        a,b = r['attempts']
        self.assertEqual(a['missing'],[[6,1],[8,2]])
        self.assertEqual(b['missing'],[])
        self.assertEqual(b['divider_mm'],.4)
        self.assertAlmostEqual(b['openings_mm'][1],35)
        self.assertGreater(b['openings_mm'][0],35)
        self.assertNotEqual(a['sha256'],b['sha256'])
        self.assertNotEqual(a['mesh_sha256'],b['mesh_sha256'])
        self.assertFalse(r['print_ready'])
        self.assertEqual(original,{f.name:workflow.digest(f) for f in self.source.iterdir()})
        self.assertIn('unresolved divider paths',workflow.check(self.jobs/a['job']))
        part = self.jobs/b['job']
        self.assertFalse(any('divider' in e for e in workflow.check(part)))
        (part/'dividers.json').write_text('{}')
        self.assertIn('missing, mismatched or changed divider evidence',workflow.check(part))

    def test_saved_case(self):
        from dtp import case_study
        self.enterContext(patch.object(case_study,'ROOT',self.jobs.parent))
        result = repair.run('source','seed-r1',.8)
        names = [row['job'] for row in result['attempts']]
        with patch.object(studio,'slice_project',side_effect=AssertionError):
            report = case_study.run('comparison',names)
        data = repair.read(report.parent/'comparison.json')
        self.assertEqual([len(t['missing']) for t in data['trays']],[2,0])
        self.assertFalse(data['print_ready'])
        (self.jobs/names[0]/'dividers.json').write_text('{}')
        with self.assertRaises(ValueError):
            case_study.run('changed',names)

    def test_bottom_fill_trial(self):
        files = template((self.source/'model.stl').read_bytes())
        baseline = SETTINGS|dict(bottom_surface_pattern='monotonic',initial_layer_line_width='0.4',
                                 elefant_foot_compensation='0')
        files[studio.SETTINGS] = json.dumps(baseline).encode()
        self.project.unlink()
        save(self.project,files)
        def slice_fill(job,files,settings):
            self.assertEqual(settings,baseline|dict(bottom_surface_pattern='concentric' if job.name.endswith('rings') else 'monotonic'))
            files = files|{studio.SETTINGS:json.dumps(settings).encode()}
            fake_slice(job,files,settings,[])
            if settings==baseline:
                # Remove one entire extrusion, leaving an interior first-layer strip.
                gcode = commands(.2).replace('G1 X10 Y20.2\nG1 X130 E1\n','')
                gcode = gcode.replace('G1 X10 Y','G1 X10.2 Y').replace('G1 X130 E1','G1 X129.8 E1')
                (job/(job.name+'.gcode.3mf')).unlink()
                save(job/(job.name+'.gcode.3mf'),files|{studio.PLATE:gcode})
        self.slice.side_effect = slice_fill
        self.assertEqual(repair.run('hold','seed-r1')['status'],'blocked')
        result = repair.run('fill','seed-r1',retry_fill=True)
        self.assertEqual(result.get('selected'),'fill-base-rings',result)
        self.assertEqual(result['attempts'][0]['baseline']['job'],'fill-base')
        self.assertEqual(self.slice.call_count,3)

    def test_locked_budget_and_no_op(self):
        self.defects = [[(7,1)],[(7,1)],[],[(7,1)]]
        for name,cap,n,expected in [('one',None,2,'locked'),('two',.2,2,'infeasible'),
                                    ('three',1,2,'no_defect'),('four',1,1,'budget')]:
            result = repair.run(name,'seed-r1',cap,n)
            self.assertEqual(result['status'],expected,result)
            self.assertEqual(len(result['attempts']),1)

    def test_regression(self):
        self.defects = [[(6,1),(7,1)],[(8,2)]]
        r = repair.run('study','seed-r1',.8)
        self.assertEqual(r['status'],'no_improvement')
        self.assertNotIn('selected',r)

    def test_exterior_and_stale(self):
        self.defects = [[(8,3)]]
        r = repair.run('study','seed-r1',.8)
        self.assertEqual(r['status'],'blocked')
        self.assertIn('exterior',r['reason'])
        (self.source/'model.stl').write_bytes(b'changed')
        self.assertEqual(repair.run('stale','seed-r1',.8)['status'],'blocked')
        self.assertEqual(self.slice.call_count,1)

    def test_matching_name_with_default_machine(self):
        for key in ('printable_area','machine_start_gcode','machine_end_gcode'):
            with self.assertRaisesRegex(ValueError,'installed preset'):
                repair.check_profile(SETTINGS|{key:'default'})

    def test_wrong_profile(self):
        with patch.object(profiles,'discover',return_value={}):
            self.assertEqual(repair.run('study','seed-r1',.8)['status'],'blocked')
        self.slice.assert_not_called()

    def test_bound_source(self):
        path = self.source/'seed-r1.gcode.3mf'
        save(path,template((self.source/'model.stl').read_bytes())|{studio.PLATE:commands(.2,[(9,1)])})
        result = repair.run('unbound','seed-r1',.8)
        self.assertIn('unbound',result['reason'])
        self.slice.assert_not_called()
        review = repair.read(self.source/'review.json')
        review.update(plate=1,sliced_file=path.name,sha256=workflow.digest(path))
        redesign.write(self.source/'review.json',review)
        self.defects = [[]]
        result = repair.run('bound','seed-r1',.8)
        self.assertEqual(result['status'],'paths_recovered',result)
        self.assertEqual(result['attempts'][0]['sha256'],workflow.digest(path))
        self.assertTrue(any('Studio result missing' in n for n in result['attempts'][0]['pending']))
        self.assertEqual(self.slice.call_count,1)

    def test_saved_studio_result(self):
        path = self.source/'seed-r1.gcode.3mf'
        save(path,template((self.source/'model.stl').read_bytes())|{studio.PLATE:commands(.2)})
        review = repair.read(self.source/'review.json')
        review.update(plate=1,sliced_file=path.name,sha256=workflow.digest(path))
        redesign.write(self.source/'review.json',review)
        for name,code,plate in [('failed',1,1),('wrong',0,2),('warn',0,1)]:
            redesign.write(self.source/'result.json',dict(return_code=code,
                sliced_plates=[dict(id=plate,warning_message='check plate')]))
            result = repair.run(name,'seed-r1',.8,retry_fill=True)
            if code or plate!=1:
                self.assertEqual(result['status'],'blocked')
                self.assertNotIn('selected',result)
                continue
            self.assertIn('Studio plate warning. Inspect result.json.',result['attempts'][0]['pending'])
            job = self.jobs/result['selected']
            self.assertFalse(any('divider' in e for e in workflow.check(job)))
            (job/'result.json').write_text('{}')
            self.assertIn('missing, mismatched or changed divider evidence',workflow.check(job))
            self.assertEqual(repair.run('changed',job.name,.8)['status'],'blocked')
        self.slice.assert_not_called()

    def test_incomplete_or_foreign_paths(self):
        obs = repair.read(self.source/'measurements.json')
        code = commands(.2)
        for new in (code.replace('Z_HEIGHT: 23','Z_HEIGHT: 23.2'),
                    code.replace('X52.4','X47.4'),
                    code.replace('G1 X52.4','G3 X52.4'),
                    code.replace('Outer wall','Support')):
            with self.assertRaises(ValueError):
                dividers.inspect(new,(10,10,0),obs,SETTINGS)

    def test_limit(self):
        b = DividerBrief(divider=.2,side_min=39.3)
        self.assertIsNone(dividers.wider(b,35,.4,1))
        self.assertEqual(dividers.wider(DividerBrief(divider=.2),35,.4,.307).divider,.307)
