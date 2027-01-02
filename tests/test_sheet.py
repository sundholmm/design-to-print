import copy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workflow as w
from dtp import sheet


def circle(x, y, d):
    return {'circle': {'center': [x, y], 'radius': d/2}}


def rectangle(x0, y0, x1, y1):
    p = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    return {'segments': [{'line': [a, b]} for a, b in zip(p, p[1:]+p[:1])]}


def channel(t=2., outside=3.7, base=60., leg=30., depth=50., k=.4, directions=('up', 'up'), cuts=()):
    """Flat pattern of a strip with two 90 degree bends. base and leg are flat lengths between tangents.

    The first bend starts at x = 0, so the base spans from the allowance to allowance + base."""
    inner = outside-t
    allowance = math.pi/2*(inner+k*t)
    rows = []
    for i, (x, way) in enumerate(zip((allowance/2, allowance*1.5+base), directions), 1):
        rows.append(dict(bend=i, angle_deg=90., included_angle_deg=90., radius=inner, direction=way, allowance=allowance,
                         length=depth, start=[x, 0.], end=[x, depth]))
    length = 2*(leg+allowance)+base
    return dict(body='Part', rule='r', thickness=t, k_factor=k, flat_size_mm=[length, depth, t],
                blank_size_mm=[max(length, depth), min(length, depth)], cutout_shapes=list(cuts),
                outline_shapes=[rectangle(-leg, 0., length-leg, depth)], bends=rows, pockets=[], rolls=0, perforations=[])


def holes(*diameters, **extra):
    return dict(groups=[], unchecked=[], holes=[dict(body='Part', diameter=d, through=True, off_normal=False, **extra) for d in diameters])


def body(t=2., *radii):
    return dict(thickness_mm=t, bend_radii_mm=list(radii), surface=[0, 0, 0])


def step(flat, extra=0., **changes):
    """Reopened STEP file of a channel: flat panels and two bends with their middle layer at full length, less the holes."""
    t, (length, depth, _) = flat['thickness'], flat['flat_size_mm']
    volume = (length-sum(b['allowance'] for b in flat['bends']))*depth*t
    volume += sum(math.pi/2*(b['radius']+t/2)*depth*t for b in flat['bends'])
    volume -= sum(math.pi*c['circle']['radius']**2*t for c in flat['cutout_shapes'])
    return dict(bodies=[dict(name='Part', closed=True, volume_mm3=volume+extra) | changes], timeline=[dict(type='BaseFeature')])


def results(*documents, material='Al 5052', rules=None):
    report = sheet.evaluate(rules or sheet.profile('jlccnc'), sheet.read(documents), material)
    return {r['id']: r for r in report['results']}, report


class TestProfile(unittest.TestCase):
    def test_every_limit_is_sourced(self):
        for path in sheet.SUPPLIERS.glob('*.json'):
            data = sheet.profile(path.stem)
            self.assertEqual(data['id'], path.stem)
            for field, bad in (('source', ''), ('read', 'recently'), ('status', 'certain')):
                changed = copy.deepcopy(data)
                changed['limits'][0][field] = bad
                with self.assertRaises(ValueError):
                    sheet.verify_profile(changed)
        for name in ('../jlccnc', 'nobody', None):
            with self.assertRaises(ValueError):
                sheet.profile(name)


class TestRules(unittest.TestCase):
    def test_clean_part_passes_every_rule(self):
        found, report = results(channel(), holes(), body(2., 1.7, 1.7), step(channel()))
        self.assertEqual({r['result'] for r in found.values()}, {'pass'})
        self.assertTrue(report['complete'])
        self.assertFalse(report['authorization'])

    def test_radius_is_outside_and_matches_every_listed_thickness(self):
        rule = next(r for r in sheet.profile('jlccnc')['limits'] if r['id'] == 'bend_radius')
        for thickness, outside in rule['by_thickness'].items():
            t = float(thickness)
            self.assertEqual(results(channel(t, outside))[0]['bend_radius']['result'], 'pass')
            tools = rule['other_tooling']
            for wrong in (outside+.3, outside-.1, tools['at_most']+t+.1):
                # Other listed tools leave the question open. They never turn a miss into a pass.
                listed = any(tools['at_least'] <= r <= tools['at_most'] for r in (wrong, wrong-t))
                row = results(channel(t, wrong))[0]['bend_radius']
                self.assertEqual(row['result'], 'unknown' if listed else 'fail', (t, wrong))
                self.assertIn(f'inside radius of {outside-t:g} mm', row['detail'])
                plain = copy.deepcopy(sheet.profile('jlccnc'))
                for limit in plain['limits']:
                    limit.pop('other_tooling', None)
                self.assertEqual(results(channel(t, wrong), rules=plain)[0]['bend_radius']['result'], 'fail')
        # A stocked thickness without a table row has no verdict.
        found = results(channel(.8, 1.5))[0]
        self.assertEqual((found['thickness']['result'], found['bend_radius']['result']), ('pass', 'unknown'))

    def test_missing_data_is_unknown(self):
        flat = channel(cuts=[circle(30, 25, 5)])
        full = dict(flat=flat, holes=holes(5.), body=body(2., 1.7), step=step(flat))
        for absent, expected in (('holes', {'hole_diameter', 'hole_diameter_advice', 'metric_threads', 'drawing', 'other_features', 'finished_shape'}),
                                 ('body', {'one_thickness'}), ('step', {'finished_shape'})):
            found = results(*(v for k, v in full.items() if k != absent))[0]
            self.assertEqual({k for k, r in found.items() if r['result'] != 'pass'}, expected)
            self.assertEqual({found[k]['result'] for k in expected}, {'unknown'})
        found = results(full['holes'], full['body'])[0]
        self.assertEqual({k for k, r in found.items() if r['result'] == 'pass'}, {'material', 'thickness', 'one_thickness', 'metric_threads'})
        self.assertEqual(results(full['flat'], material=None)[0]['material']['result'], 'unknown')
        self.assertEqual(results(full['flat'], material='Unobtainium')[0]['material']['result'], 'fail')
        # An inspection that skipped part of the body covers nothing.
        for gap in (dict(unchecked=[dict(body='Part', reason='mesh')]), dict(outside_within=1)):
            self.assertEqual(results(full['flat'], full['holes'] | gap)[0]['hole_diameter']['result'], 'unknown')
        self.assertEqual(results(full['flat'], holes())[0]['hole_diameter']['result'], 'unknown')

    def test_flange_reads_both_ways(self):
        # Strict reading is the flat leg, generous reading adds the setback, which is the outside radius at 90 degrees.
        for leg, expected in ((8., 'pass'), (7.9, 'unknown'), (8-3.7, 'unknown'), (8-3.8, 'fail')):
            row = results(channel(leg=leg))[0]['flange']
            self.assertEqual(row['result'], expected, leg)
            self.assertAlmostEqual(row['measured'][0], leg, 3)
            self.assertAlmostEqual(row['measured'][1], leg+3.7, 3)

    def test_panel_between_bends(self):
        for base, expected in ((12., 'pass'), (11.9, 'unknown'), (12-2*3.7-.1, 'fail')):
            found = results(channel(base=base))[0]
            self.assertEqual(found['u_width']['result'], expected)
            self.assertEqual(found['offset_width']['detail'], 'none in this part')
        found = results(channel(base=10., directions=('up', 'down')))[0]
        self.assertEqual((found['offset_width']['result'], found['u_width']['detail']), ('pass', 'none in this part'))
        self.assertEqual(results(channel(1.5, 2.75))[0]['u_width']['result'], 'unknown')

    def test_hole_to_bend_is_independent_of_k_factor(self):
        for k in (.3, .5):
            tangent = math.pi/2*(1.7+2*k)
            for room, expected in ((6., 'pass'), (5.9, 'unknown'), (6-3.7-.1, 'fail'), (-1., 'fail')):
                cut = circle(tangent+room+2.5, 25, 5)
                row = results(channel(k=k, cuts=[cut]), holes(5.))[0]['round_hole_to_bend']
                self.assertEqual(row['result'], expected, room)
            square = rectangle(tangent+7, 20, tangent+17, 30)
            found = results(channel(k=k, cuts=[square]), holes())[0]
            self.assertEqual(found['other_hole_to_bend']['result'], 'unknown')
            self.assertEqual(found['round_hole_to_bend']['detail'], 'none in this part')

    def test_hole_size_spacing_and_edge(self):
        x = math.pi/2*(1.7+.8)+20
        for gap, expected in ((1., 'pass'), (.9, 'fail')):
            found = results(channel(cuts=[circle(x, 25, 4), circle(x+4+gap, 25, 4)]), holes(4., 4.))[0]
            self.assertEqual(found['hole_spacing']['result'], expected)
            self.assertAlmostEqual(found['hole_spacing']['measured'], gap, 3)
        for edge, expected in ((3., 'pass'), (2.9, 'fail')):
            row = results(channel(cuts=[circle(x, 2+edge, 4)]), holes(4.))[0]['hole_to_edge']
            self.assertEqual((row['result'], row['status']), (expected, 'blog'))
        found = results(channel(6., 12., base=100, leg=60, cuts=[circle(60, 25, 2.9)]), holes(2.9))[0]
        self.assertEqual(found['hole_diameter']['result'], 'fail')
        found = results(channel(cuts=[circle(x, 25, 1.5)]), holes(1.5))[0]
        self.assertEqual((found['hole_diameter']['result'], found['hole_diameter_advice']['result']), ('pass', 'fail'))

    def test_limits_of_size_and_stock(self):
        self.assertEqual(results(channel(depth=800.))[0]['blank_length']['result'], 'pass')
        self.assertEqual(results(channel(depth=800.1))[0]['blank_length']['result'], 'fail')
        self.assertEqual(results(channel(t=1.9))[0]['thickness']['result'], 'fail')

    def test_threads_and_uncovered_features_never_pass_silently(self):
        x = math.pi/2*(1.7+.8)+30
        flat = channel(cuts=[circle(x, 25, 5)])
        for name, expected in (('M6', 'pass'), ('1/4-20 UNC', 'fail')):
            found = results(flat, holes(5., thread=dict(designation=name)))[0]
            self.assertEqual((found['metric_threads']['result'], found['drawing']['result']), (expected, 'unknown'))
        found = results(flat, holes(5., countersink=dict(diameter=9, angle_deg=90)))[0]
        self.assertEqual(found['other_features']['result'], 'unknown')
        found = results(flat | dict(rolls=1), holes(5.))[0]
        self.assertEqual((found['bend_radius']['result'], found['other_features']['result']), ('unknown', 'unknown'))

    def test_shape_added_after_the_flat_pattern_never_passes(self):
        cut = circle(30, 25, 5)
        for k in (.3, .5):                      # The comparison must not depend on the K-factor.
            flat = channel(k=k, cuts=[cut])
            common = (flat, holes(5.), body(2., 1.7))
            self.assertEqual(results(*common, step(flat))[0]['finished_shape']['result'], 'pass')
            # A shallow press of constant thickness gains little volume. A missing cut-out gains more.
            for extra in (5., -5., math.pi*2.5**2*2):
                found, report = results(*common, step(flat, extra))
                self.assertEqual(found['finished_shape']['result'], 'unknown')
                self.assertIn('stamp', found['finished_shape']['detail'])
                self.assertFalse(report['complete'])
        # Bodies that cannot be compared give no verdict.
        for changes in (dict(closed=False), dict(volume_mm3=None)):
            self.assertEqual(results(*common, step(flat, **changes))[0]['finished_shape']['result'], 'unknown')
        # Fasteners modelled as solids are left out. The sheet is found by name.
        both = step(flat)
        both['bodies'].append(dict(name='Nut', closed=True, volume_mm3=50.))
        self.assertEqual(results(*common, both)[0]['finished_shape']['result'], 'pass')
        # A design with its own features, or a plain measurement, is not the exported file.
        for other in (step(flat) | dict(timeline=[dict(type='Flange')]), dict(bodies=step(flat)['bodies'])):
            self.assertIn('STEP', results(*common, other)[0]['finished_shape']['detail'])

    def test_geometry(self):
        quarter = [{'arc': dict(center=[c, 0], radius=2., start_deg=a, sweep_deg=180)} for c, a in ((10, -90), (0, 90))]
        slot = sheet.shape({'segments': [{'line': [[0, -2], [10, -2]]}, quarter[0], {'line': [[10, 2], [0, 2]]}, quarter[1]]})
        self.assertAlmostEqual(sheet.width(slot), 4, 2)
        self.assertAlmostEqual(sheet.gap(slot, sheet.shape(circle(5, 10, 6))), 5, 3)
        self.assertEqual(sheet.gap(slot, sheet.shape(circle(5, 0, 1))), 0)
        halves = {'segments': [{'arc': dict(center=[1, 2], radius=3, start_deg=a, sweep_deg=180)} for a in (0, 180)]}
        self.assertEqual(sheet.shape(halves), ((1, 2), 3))
        angle = math.radians(30)
        turned = [(x*math.cos(angle)-y*math.sin(angle), x*math.sin(angle)+y*math.cos(angle)) for x, y in ((0, 0), (9, 0), (9, 4), (0, 4))]
        self.assertAlmostEqual(sheet.width(turned), 4)
        with self.assertRaises(sheet.Missing):
            sheet.width([(0, 0), (9, 0), (9, 9), (6, 9), (6, 3), (0, 3)])

    def test_rotating_the_flat_changes_nothing(self):
        flat = channel(cuts=[circle(30, 20, 5), rectangle(40, 20, 46, 30)])
        c, s = math.cos(.7), math.sin(.7)

        def turn(v):
            if isinstance(v, list) and len(v) == 2 and all(isinstance(n, (int, float)) for n in v):
                return [v[0]*c-v[1]*s, v[0]*s+v[1]*c]
            if isinstance(v, list):
                return [turn(x) for x in v]
            return {k: x if k in ('blank_size_mm', 'flat_size_mm') else turn(x) for k, x in v.items()} if isinstance(v, dict) else v
        first, second = (results(f, holes(5.))[0] for f in (flat, turn(flat)))
        for key, row in first.items():
            self.assertEqual(row['result'], second[key]['result'], key)
            if 'measured' in row and key != 'material':
                a, b = (v if isinstance(v, list) else [v] for v in (row['measured'], second[key]['measured']))
                for x, y in zip(a, b, strict=True):
                    self.assertAlmostEqual(x, y, 2, key)


class TestInput(unittest.TestCase):
    def test_sources_must_agree(self):
        flat = channel()
        table = dict(format='json', bends=2, text=json.dumps(flat))
        self.assertEqual(sheet.read([[flat, table, holes()]])['flat'], flat)
        self.assertEqual(sheet.read([table])['flat'], flat)
        other = channel(outside=4.)
        # A results list may measure twice. The last reply is current, but two files leave no order.
        self.assertEqual(sheet.read([[flat, other]])['flat'], other)
        for bad in ([flat, other], [[other, table]], [flat, body(3.)], [[flat, flat | dict(body='Other')]],
                    [[{}, {'errors': []}]], [{'results': [flat], 'error': {}}]):
            with self.assertRaises(ValueError):
                sheet.read(bad)
        self.assertEqual(results(flat, body(2., 9.))[0]['bend_radius']['result'], 'unknown')
        broken = copy.deepcopy(flat)
        del broken['bends'][0]['allowance']
        with self.assertRaises(ValueError):
            results(broken)


class TestJob(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(w, 'ROOT', Path(tmp.name))
        root.start()
        self.addCleanup(root.stop)
        (w.ROOT/'profile.example.json').write_text('{}')
        self.job = w.ROOT/'jobs/part'
        w.init(self.job, 'sheet_metal')

    def edit(self, **values):
        path = self.job/'review.json'
        data = json.loads(path.read_text())
        data.update(values)
        path.write_text(json.dumps(data))
        return data

    def measure(self, *documents):
        (self.job/'measured.json').write_text(json.dumps(list(documents)))
        return sheet.record(self.job, ['measured.json'], 'jlccnc', 'Al 5052')

    def ready(self):
        part = self.job/'part.step'
        part.write_text('ISO-10303-21;\n')
        data = self.edit(revision='a', step_file=part.name, sha256=w.digest(part), fit_plan=dict(kind='standalone', interfaces=[]),
                         mechanics=dict(version=1, classification='decorative', exemption='Synthetic cover without loads'))
        for item in data['checks'].values():
            item.update(status='pass', evidence='brief.md')
        self.edit(checks=data['checks'])

    def test_final_check_without_a_slice(self):
        self.assertTrue(w.check(self.job))
        self.ready()
        self.assertIn('measure the sheet', w.check(self.job)[0])
        self.measure(channel(), holes(), body(2., 1.7), step(channel()))
        for stage in ('preflight', 'design', 'check'):
            self.assertEqual(w.check(self.job, stage=stage), [])
        report = w.report(self.job)
        self.assertTrue(report['complete'])
        self.assertFalse(report['print_ready'] or report['authorization'])
        self.assertIn('STEP', report['message'])
        (self.job/'part.step').write_text('ISO-10303-21; changed')
        self.assertEqual(w.check(self.job), ['missing or changed STEP file'])
        self.ready()
        (self.job/'measured.json').write_text('[]')
        self.assertIn('changed', w.check(self.job)[0])

    def test_findings_hold_the_job_until_answered(self):
        self.ready()
        flat = channel(outside=2.9, cuts=[circle(40, 25, 1.5)])
        self.measure(flat, holes(1.5), body(2., .9), step(flat))
        errors = w.check(self.job)
        self.assertEqual([e.split()[0] for e in errors], ['bend_radius', 'hole_diameter_advice'])
        data = json.loads((self.job/'review.json').read_text())
        data['sheet']['accepted'] = {k: dict(reason='Discussed') for k in ('bend_radius', 'hole_diameter_advice')}
        self.edit(sheet=data['sheet'])
        data['sheet']['accepted']['bend_radius']['evidence'] = 'brief.md'
        self.edit(sheet=data['sheet'])
        # Advice can be set aside with a reason. A failed official limit cannot, even with evidence.
        notes = []
        self.assertEqual([e.split()[0] for e in w.check(self.job, notices=notes)], ['bend_radius'])
        self.assertEqual(sum('Accepted, not passed' in n for n in notes), 1)

        # Where the official table is silent, the supplier's answer must be on file.
        self.measure(channel(.8, 1.5), holes(), body(.8, .7), step(channel(.8, 1.5)))
        data = json.loads((self.job/'review.json').read_text())
        self.assertEqual(data['sheet']['accepted'], {})
        silent = {'bend_radius', 'u_width'}
        for evidence, expected in (({}, silent), (dict(evidence='brief.md'), set())):
            data['sheet']['accepted'] = {k: dict(reason='Supplier confirmed', **evidence) for k in silent}
            self.edit(sheet=data['sheet'])
            self.assertEqual({e.split()[0] for e in w.check(self.job)}, expected)

    def test_formed_shape_needs_the_suppliers_answer(self):
        self.ready()
        for flat, extra, expected in ((channel(), 50., {'finished_shape'}), (channel() | dict(beads=[{}]), 50., {'finished_shape', 'other_features'})):
            self.measure(flat, holes(), body(2., 1.7), step(flat, extra))
            data = json.loads((self.job/'review.json').read_text())
            for evidence, left in (({}, expected), (dict(evidence='brief.md'), set())):
                data['sheet']['accepted'] = {k: dict(reason='Supplier confirmed', **evidence) for k in expected}
                self.edit(sheet=data['sheet'])
                self.assertEqual({e.split()[0] for e in w.check(self.job)}, left)

    def test_functional_part_keeps_the_critique_without_poses(self):
        self.ready()
        self.measure(channel(), holes(), body(2., 1.7), step(channel()))
        load = dict(id='pull', case='operation', critical=True, confidence='medium', region='flange', restraint='base',
                    repetition='static', consequence='falls', direction=[0, 0, 1], magnitude=dict(value=20, unit='N'), source='estimated')
        option = dict(access='open', maintenance='none', consequence='minor')
        kinds = ('current', *w.mechanics.ALTERNATIVES)
        record = dict(version=1, classification='functional', status='provisional',
                      function={k: 'described here' for k in w.mechanics.FUNCTION},
                      features=[dict(id='flange', kind='bracket', critical=True, where='side', roles=['carry'], loads=[load],
                                     failure=dict(mode='tension', location='bend'))],
                      approach=dict(must_do='hold a load', fixed=['bolt spacing'], inherited=[], decision='current', reason='fewest parts',
                                    options=[option | dict(name=k, kind=k) for k in kinds]))
        self.edit(mechanics=record)
        errors = w.check(self.job)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn('no recorded critique', errors[0])
        record['approach']['doubts'] = [dict(doubt='A bought part may do', response='None has the spacing', settled_by='evidence',
                                             favours=kinds[1])]
        self.edit(mechanics=record)
        notes = []
        self.assertEqual(w.check(self.job, notices=notes), [])
        self.assertTrue(any('not checked' in n for n in notes))
        # The same record on a print still needs its poses.
        self.edit(job_type='3d_print')
        self.assertTrue(any('pose' in e for e in w.check(self.job, stage='preflight')))

    def test_job_type(self):
        self.edit(job_type='casting')
        self.assertIn('unknown job type', w.check(self.job)[0])
        with self.assertRaises(ValueError):
            w.init(w.ROOT/'jobs/other', 'casting')
        # Reviews from before the field are prints.
        w.init(w.ROOT/'jobs/print')
        path = w.ROOT/'jobs/print/review.json'
        data = json.loads(path.read_text())
        named = w.check(path.parent)
        del data['job_type']
        path.write_text(json.dumps(data))
        self.assertEqual(w.check(path.parent), named)
        self.assertIn('slicer', named)
        with self.assertRaises(ValueError):
            sheet.record(path.parent, ['brief.md'], 'jlccnc', 'Al 5052')


if __name__ == '__main__':
    unittest.main()
