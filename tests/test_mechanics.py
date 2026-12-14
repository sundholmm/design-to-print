"""Force and print orientation review. Synthetic fixtures only, no hardware or private data."""
import contextlib
import copy
import io
from contextlib import closing
import json
import sqlite3
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import client_bridge
import workflow
from dtp import mechanics as m
from dtp import quality
from tests.test_mesh import binary
from tests.test_screen import box

try:
    from dtp import improve, screen
except ModuleNotFoundError as e:
    if e.name not in ('numpy', 'PIL', 'shapely'):
        raise
    improve = None

MATERIAL, PROCESS = 'Synthetic ABS', 'Synthetic 0.20 mm'
SECTION = dict(root_thickness_mm=1.6, root_width_mm=4, bend_length_mm=12, root_radius_mm=.5)
NOTES = dict.fromkeys(m.CONVENIENCE, 'Synthetic note')


def load(name, case, direction=(1, 0, 0)):
    return dict(id=name, case=case, region='hook tip', restraint='flange', direction=list(direction),
                magnitude=dict(value=.9, unit='mm'), source='derived', confidence='medium',
                repetition='ten insertions', consequence='panel falls out', critical=True)


def arm(name='arm-1', axis=(0, 0, 1), **extra):
    """An upright snap arm. A sideways push at the tip pulls along the arm at its root."""
    return dict(id=name, kind='snap', critical=True, where='flange side', location_mm=[4, 0, 2], roles=['move', 'retain'],
                loads=[load(name+'-insert', 'installation'), load(name+'-hold', 'retention', (0, 0, -1))],
                failure=dict(mode='tension', location='root at the flange', tensile_axis=list(axis),
                             interface='layer plane at the root'),
                section=dict(SECTION), sections='sections.md', motion_review='motion.md',
                motion=dict(opening_mm=9, hook_span_mm=10.8, seated_span_mm=9, clearance_mm=1, contact_mm=12, tip_mm=12), **extra)


def pose(name, degrees, axis=(1, 0, 0), **extra):
    row = dict(id=name, datum='flange face on the bed, arm axis along +Z', axis=list(axis), angle_deg=degrees,
               feasible=True, support='none' if not degrees else 'removable', support_where='outside of the flange',
               convenience=dict(NOTES))
    return row | extra


CRITIQUE = dict(doubt='A screw would be simpler than a flexing arm', response='No tool access from the front. Compared in the options',
                settled_by='evidence', favours='standard_hardware')


def approach(**extra):
    """The need, its constraints and every kind of alternative, compared before CAD."""
    option = dict(access='from the front', maintenance='replace the retainer alone', consequence='panel rattles')
    return dict(must_do='Hold the panel and let it come off by hand', fixed=['opening size'], inherited=[],
                options=[dict(option, name=k, kind=k) for k in (*m.ALTERNATIVES, 'current')], decision='current',
                reason='No fastener access from the front') | dict(doubts=[dict(CRITIQUE)]) | extra


def snap_record(selected='side'):
    poses = [pose('upright', 0, role='current'), pose('tilt', 45), pose('side', 90)]
    return dict(version=1, classification='functional', status='provisional', approach=approach(),
                function=dict(purpose='hold a panel', contact='hook on the panel edge', restraint='flange on the housing',
                              motion='arms deflect inward during insertion', assembly='push in before the screw',
                              environment='indoor, room temperature'),
                features=[arm()], poses=poses,
                selected=dict(pose=selected, rationale='Root tension stays within layers', controlling_load='arm-1-insert',
                              weakest='arm-1', mitigation='Blend the root', next_check='Insertion and recovery coupon',
                              rejected={p['id']: 'Synthetic reason' for p in poses if p['id'] != selected}))


def options(keep):
    return lambda r: r['approach'].update(options=[o for o in r['approach']['options'] if keep(o['kind'])])


def doubts(*rows):
    return lambda r: r['approach'].update(doubts=list(rows))


def field(**fields):
    return lambda r: r['approach'].update(fields)


def cited(*rows):
    """An earlier failure compared in the usual way, with any doubts that answer it."""
    return lambda r: (r.update(prior_failures=[dict(failure=1, changed=['geometry'], explanation='Longer bend and blended root')]),
                      r['approach']['doubts'].extend(rows))


EXTRA = dict(name='friction fit', kind='simpler_mechanism', access='push in', maintenance='loosens with wear', consequence='panel works loose')
FAILED = dict(kind='clip', mode='tension', alignment=0., strain=.02, travel_mm=1., section={}, material='Synthetic', process='Synthetic',
              facts=['Arm cracked at its root on removal'], hypotheses=[], source='elsewhere')
MISSING = 'compare ways to meet the need before CAD (approach record). Missing — '
OPEN = 'open doubt about the approach'
ARGUE = 'the critique never argues for an alternative'
# What was planned, the change to a complete record, the reasons it is held and whether an earlier failure of this feature type exists.
APPROACHES = [
    ('alternatives compared, one objection settled by evidence', None, []),
    ('standard hardware chosen, critique speaks for the first idea',
     field(decision='standard_hardware', doubts=[dict(CRITIQUE, favours='current')]), []),
    ('first idea dropped from the table, simpler mechanism chosen',
     lambda r: (options(lambda k: k != 'current')(r), field(decision='simpler_mechanism')(r)), []),
    ('two simpler mechanisms compared', lambda r: r['approach']['options'].append(dict(EXTRA)), []),
    ('objection settled by a planned test', doubts(dict(CRITIQUE, settled_by='test')), []),
    ('objection settled by a design change', doubts(dict(CRITIQUE, settled_by='change')), []),
    ('several objections, one speaks for an alternative',
     doubts(dict(CRITIQUE), dict(doubt='Part count keeps growing', response='Counted against the screw option', settled_by='evidence')), []),
    ('exploratory work with the comparison and critique done', lambda r: r.update(status='exploratory', experiment='Insertion coupon'), []),
    ('earlier failure compared and answered as a doubt',
     cited(dict(failure=1, doubt='An arm like this cracked at its root', response='Kept the arm with a longer bend', settled_by='change')), [], True),

    ('the feature is dropped on paper but still designed', field(decision='eliminate'),
     ['the approach chose to do without the feature, yet arm-1 is still recorded as critical']),
    ('exploratory work that skips the comparison', lambda r: (r.pop('approach'), r.update(status='exploratory', experiment='Insertion coupon')),
     ['Restate what the assembly must do']),
    ('straight to the mechanism, nothing compared', lambda r: r.pop('approach'), ['Restate what the assembly must do']),
    ('only the first idea is on the table', options(lambda k: k == 'current'),
     [MISSING+'doing without the feature as an option of kind eliminate; a simpler mechanism as an option of kind simpler_mechanism; standard hardware']),
    ('never asked whether the feature is needed', options(lambda k: k != 'eliminate'), [MISSING+'doing without the feature as an option of kind eliminate']),
    ('standard hardware never considered', options(lambda k: k != 'standard_hardware'), [MISSING+'standard hardware as an option of kind standard_hardware']),
    ('assembly order never considered', options(lambda k: k != 'assembly_sequence'), [MISSING+'a different assembly sequence as an option']),
    ('the need is still a placeholder', field(must_do='tbd'), [MISSING+'what the assembly must do']),
    ('no constraint is known to be fixed', field(fixed=[]), [MISSING+'at least one fixed constraint']),
    ('an alternative without its consequence of failure', lambda r: r['approach']['options'][2].pop('consequence'), [MISSING+'standard_hardware lacks consequence']),
    ('an alternative of no known kind', lambda r: r['approach']['options'].append(dict(EXTRA, name='magnets', kind='magic')), [MISSING+'magnets lacks a kind among']),
    ('the choice was never compared', field(decision='magnets'), [MISSING+'a decision naming one of the complete options']),
    ('the chosen option lacks installation access', lambda r: r['approach']['options'][-1].pop('access'),
     [MISSING+'current lacks access; a decision naming one of the complete options']),
    ('a choice without a reason', field(reason=''), [MISSING+'the reason for the decision']),
    ('nobody argued against the choice', doubts(), ['the chosen approach has no recorded critique']),
    ('the critique only agrees with the choice', doubts(dict(CRITIQUE, favours='current')), [ARGUE]),
    ('the critique favours something never compared', doubts(dict(CRITIQUE, favours='a rivet')), [ARGUE]),
    ('an objection nobody answered', doubts(dict(CRITIQUE), dict(doubt='Each fix has added a part')), [OPEN+' — Each fix has added a part']),
    ('an answer that does not say what settles it', doubts(dict(CRITIQUE), dict(doubt='The arm does two jobs', response='It will be fine')),
     [OPEN+' — The arm does two jobs']),
    ('a doubt jotted down as a bare remark', doubts(dict(CRITIQUE), 'too complex'), [OPEN+' — too complex. Answer it']),
    ('earlier failure compared but the approach never reopened', cited(), ['earlier clip failure 1 under similar conditions reopens the approach'], True),
]


def approach_case(change, root=None):
    record = snap_record()
    if change:
        change(record)
    return preflight(record, root)[:2]


def preflight(record, root=None):
    return m.review(dict(schema=3, mechanics=record), lambda name: None, 'preflight', root)


def transform(matrix, shift=(0, 0, 0)):
    """3MF stores row vectors, so write the transpose."""
    return ' '.join(f'{matrix[j][i]:.9g}' for i in range(3) for j in range(3))+' '+' '.join(map(str, shift))


def archive(path, objects, material=MATERIAL, process=PROCESS, scale=1):
    items, resources, described, instances = [], [], [], []
    for i, (name, matrix, overrides) in enumerate(objects):
        oid = 2*i+2
        resources.append(f'<object id="{oid}" type="model"><components><component objectid="{oid-1}" '
                         'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
        placed = [[v*scale for v in row] for row in matrix]
        items.append(f'<item objectid="{oid}" transform="{transform(placed, (100+30*i, 100, 0))}" printable="1"/>')
        fields = ''.join(f'<metadata key="{k}" value="{v}"/>' for k, v in overrides.items())
        described.append(f'<object id="{oid}"><metadata key="name" value="{name}"/><metadata key="extruder" value="1"/>{fields}</object>')
        instances.append(f'<model_instance><metadata key="object_id" value="{oid}"/></model_instance>')
    path.unlink(missing_ok=True)
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('3D/3dmodel.model', '<model xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" unit="millimeter">'
                   f'<resources>{"".join(resources)}</resources><build>{"".join(items)}</build></model>')
        z.writestr('Metadata/model_settings.config', f'<config>{"".join(described)}<plate><metadata key="plater_id" value="1"/>'
                   f'{"".join(instances)}</plate></config>')
        z.writestr('Metadata/project_settings.config', json.dumps(dict(filament_settings_id=[material], print_settings_id=process)))
        z.writestr('Metadata/plate_1.gcode', 'G1 X12.3 Y8 E0.05\n')


class PoseMath(unittest.TestCase):
    def test_alignment_follows_the_tensile_axis(self):
        upright, tilt, side = m.IDENTITY, m.rotation([1, 0, 0], 45), m.rotation([1, 0, 0], 90)
        self.assertAlmostEqual(m.alignment(upright, [0, 0, 1]), 1)
        self.assertAlmostEqual(m.alignment(tilt, [0, 0, 1]), 2**-.5)
        self.assertAlmostEqual(m.alignment(side, [0, 0, 1]), 0)
        # A push along X on an upright arm scores zero. Judging the push alone would crown the worst pose.
        self.assertAlmostEqual(m.alignment(upright, [1, 0, 0]), 0)
        for axis in ([0, 0, -1], [0, 0, 250], [0, 0, 1e-12], [0, 0, -3e8]):
            self.assertAlmostEqual(m.alignment(tilt, axis), 2**-.5)
        self.assertAlmostEqual(m.alignment(m.rotation([-2, 0, 0], 45), [0, 0, 1]), 2**-.5)
        self.assertEqual([m.band(v) for v in (1, .8, .71, .35, .34, 0)],
                         ['high', 'high', 'partial', 'partial', 'low', 'low'])

    def test_roll_and_tilt_axis(self):
        tilt = m.rotation([0, 1, 0], 45)
        for degrees in (0, 37, 90, 180):
            rolled = m.compose(m.rotation([0, 0, 1], degrees), tilt)
            self.assertAlmostEqual(m.alignment(rolled, [1, 0, 0]), 2**-.5)
        # Rolling the part about its own axis before tilting changes which feature faces the layers.
        self.assertAlmostEqual(m.alignment(m.compose(tilt, m.rotation([0, 0, 1], 90)), [1, 0, 0]), 0)
        matrix, _ = m.pose_matrix(dict(axis=[0, 1, 0], angle_deg=45, roll_deg=120))
        self.assertAlmostEqual(m.alignment(matrix, [1, 0, 0]), 2**-.5)

    def test_translation_never_rotates_a_direction(self):
        record = snap_record()
        base = m.compare(record)
        for row in record['poses']:
            row['translation_mm'] = [120, -40, 7.5]
        moved = m.compare(record)
        for a, b in zip(base['poses'], moved['poses']):
            self.assertEqual(a['features']['arm-1']['alignment'], b['features']['arm-1']['alignment'])
            self.assertEqual(a['layer_normal_part'], b['layer_normal_part'])
            self.assertNotEqual(a['features']['arm-1']['bed_mm'], b['features']['arm-1']['bed_mm'])
        self.assertEqual(moved['poses'][2]['features']['arm-1']['bed_mm'], [124, -42, 7.5])

    def test_invalid_transforms(self):
        mirror = [[1, 0, 0], [0, 1, 0], [0, 0, -1]]
        scale = [[2, 0, 0], [0, 2, 0], [0, 0, 2]]
        shear = [[1, .2, 0], [0, 1, 0], [0, 0, 1]]
        for matrix in (mirror, scale, shear, [[1, 0, 0], [0, 1, 0]], [[1, 0, 0], [0, float('nan'), 0], [0, 0, 1]],
                       'identity', [[1, 0, 0], [0, 1, 0], [0, 0, True]]):
            with self.subTest(matrix=matrix):
                with self.assertRaises(ValueError):
                    m.alignment(matrix, [0, 0, 1])
                record = snap_record()
                record['poses'][1] = dict(record['poses'][1], rotation=matrix)
                self.assertTrue(any('invalid transform' in e for e in preflight(record)[0]))
        for axis in ([0, 0, 0], [1, 2], [1, 'x', 0], None, [float('inf'), 0, 0]):
            with self.assertRaises(ValueError):
                m.alignment(m.IDENTITY, axis)
        record = snap_record()
        record['poses'][2]['rotation'] = m.rotation([1, 0, 0], 80)
        self.assertTrue(any('disagrees with its axis and angle' in e for e in preflight(record)[0]))

    def test_vertical_snap_flagged_despite_large_bed_face(self):
        record = snap_record('upright')
        record['poses'][0]['convenience'].update(stability='Largest flat face on the bed', supports='None needed')
        errors, notices, table = preflight(record)
        self.assertEqual(len(errors), 1)
        self.assertIn('arm-1 root tension crosses layers in pose upright (alignment 1.00)', errors[0])
        self.assertIn('Pose side lowers it to 0.00', errors[0])
        self.assertIn('A large bed face or clean slice does not offset this', errors[0])
        rows = {r['pose']: r for r in table['poses']}
        self.assertEqual([round(rows[k]['features']['arm-1']['alignment'], 3) for k in ('upright', 'tilt', 'side')], [1, .707, 0])
        self.assertEqual([rows[k]['features']['arm-1']['flag'] for k in ('upright', 'tilt', 'side')], ['high', 'partial', 'low'])
        self.assertEqual(table['conflict_free'], ['tilt', 'side'])
        self.assertNotIn('preferred', table)
        self.assertIn('never a pass', table['limits'])
        self.assertEqual(preflight(snap_record('side'))[0], [])

    def test_push_direction_alone_is_not_the_tensile_axis(self):
        record = snap_record()
        del record['features'][0]['failure']['tensile_axis']
        self.assertTrue(any('local tensile axis' in e and 'push direction alone' in e for e in preflight(record)[0]))
        record['features'][0]['failure']['tensile_axis'] = [1, 0, 0]
        errors, notices, _ = preflight(record)
        self.assertTrue(any('tensile axis parallels the arm-1-insert push' in n for n in notices))

    def test_required_candidates_and_datum(self):
        record = snap_record()
        del record['poses'][1]
        del record['selected']['rejected']['tilt']
        self.assertTrue(any('tilt near 45°' in e for e in preflight(record)[0]))
        record = snap_record()
        record['poses'][1].update(feasible=False, reason='')
        self.assertTrue(any('tilt needs the reason it is infeasible' in e for e in preflight(record)[0]))
        record['poses'][1]['reason'] = 'Exceeds the build height'
        self.assertEqual(preflight(record)[0], [])
        record['poses'][2]['datum'] = ''
        self.assertTrue(any('named datum' in e for e in preflight(record)[0]))


class Snap(unittest.TestCase):
    def test_travel_per_side(self):
        small, large = m.snap_motion(9, 9.6, clearance_mm=1), m.snap_motion(9, 10.8, clearance_mm=1)
        self.assertEqual((small['insertion_travel_mm'], large['insertion_travel_mm']), (.3, .9))
        for row in (small, large):
            self.assertEqual(row['geometric_clearance'], 'sufficient')
            self.assertEqual(row['elastic_capacity'], 'unverified')
        self.assertEqual(m.snap_motion(9, 10.8, clearance_mm=.5)['geometric_clearance'], 'insufficient')
        self.assertEqual(m.snap_motion(9, 10.8)['geometric_clearance'], 'unknown')
        self.assertEqual(m.snap_motion(9, 10.8, sides=1)['insertion_travel_mm'], 1.8)

    def test_seated_interference_is_separate(self):
        self.assertEqual(m.snap_motion(9, 10.8, seated_span_mm=9.2)['seated_interference_mm'], .1)
        self.assertEqual(m.snap_motion(9, 10.8, seated_span_mm=8.8)['seated_interference_mm'], 0)
        self.assertIsNone(m.snap_motion(9, 10.8)['seated_interference_mm'])
        for bad in ((0, 9), (9, -1), (9, 10, None, -1), (9, 10, None, None, 3), ('9', 10)):
            with self.assertRaises(ValueError):
                m.snap_motion(*bad)

    def test_tip_travel_beyond_the_contact_point(self):
        # Load P at a from the root: deflection P a^3 / 3EI and slope P a^2 / 2EI there, straight beyond.
        for a, length in ((6, 12), (4, 12), (10, 15), (12, 12)):
            closed = (a**3/3+a**2/2*(length-a))/(a**3/3)
            row = m.snap_motion(9, 10.8, contact_mm=a, tip_mm=length, tip_clearance_mm=10, clearance_mm=1)
            self.assertAlmostEqual(row['tip_travel_mm'], .9*closed, places=4)
            self.assertEqual(row['tip_clearance'], 'sufficient')
        self.assertEqual(m.snap_motion(9, 10.8, contact_mm=6, tip_mm=12)['tip_travel_mm'], 2.25)
        # Room at the contact point says nothing about the tip.
        row = m.snap_motion(9, 10.8, clearance_mm=1, contact_mm=6, tip_mm=12, tip_clearance_mm=1)
        self.assertEqual((row['geometric_clearance'], row['tip_clearance']), ('sufficient', 'insufficient'))
        self.assertEqual(m.snap_motion(9, 10.8, clearance_mm=1, contact_mm=6, tip_mm=12)['tip_clearance'], 'unknown')
        # A hook at the very tip uses the one clearance.
        self.assertEqual(m.snap_motion(9, 10.8, clearance_mm=1, contact_mm=12, tip_mm=12)['tip_clearance'], 'sufficient')
        self.assertNotIn('tip_travel_mm', m.snap_motion(9, 10.8))
        for bad in (dict(contact_mm=6), dict(tip_mm=12), dict(contact_mm=12, tip_mm=6), dict(contact_mm=0, tip_mm=6),
                    dict(contact_mm=6, tip_mm=12, tip_clearance_mm=-1)):
            with self.assertRaises(ValueError):
                m.snap_motion(9, 10.8, **bad)

    def test_parity_with_cli_and_client(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            m.main(['snap', '9', '10.8', '--clearance', '1', '--contact', '6', '--tip', '12', '--tip-clearance', '3'])
        tool = client_bridge.call('dtp_mechanics', dict(action='snap', opening=9, span=10.8, clearance=1,
                                                        contact=6, tip=12, tip_clearance=3))
        self.assertEqual(json.loads(out.getvalue()), json.loads(tool[0]['text']))
        self.assertEqual(json.loads(out.getvalue())['insertion_travel_mm'], .9)
        self.assertEqual(json.loads(out.getvalue())['tip_clearance'], 'sufficient')


class Conflicts(unittest.TestCase):
    def test_inaccessible_support_cannot_win_on_alignment(self):
        record = snap_record('side')
        record['poses'][2].update(support='inaccessible', support_where='the screw bore')
        errors, _, table = preflight(record)
        self.assertTrue(any('selected pose side needs inaccessible support at the screw bore' in e
                            and 'Low tensile alignment alone cannot select it' in e for e in errors))
        self.assertEqual(table['poses'][2]['features']['arm-1']['alignment'], 0)
        self.assertEqual(table['conflict_free'], ['tilt'])
        record['poses'][2].update(support='unknown')
        self.assertTrue(any('side support access unknown' in e for e in preflight(record)[0]))

    def four_arms(self):
        record = snap_record('upright')
        record['features'] = [arm('arm-1', (1, 0, 0)), arm('arm-2', (-1, 0, 0)), arm('arm-3', (0, 1, 0)), arm('arm-4', (0, 0, 1))]
        record['selected'].update(controlling_load='arm-4-insert', weakest='arm-4')
        return record

    def test_one_vulnerable_arm_is_named_not_averaged(self):
        errors, _, table = preflight(self.four_arms())
        upright = table['poses'][0]
        self.assertEqual(upright['conflicts'], ['arm-4 tension crosses layers (1.00)'])
        self.assertEqual([upright['features'][f'arm-{i}']['flag'] for i in (1, 2, 3, 4)], ['low', 'low', 'low', 'high'])
        self.assertEqual(len(errors), 1)
        self.assertIn('arm-4 root tension crosses layers in pose upright', errors[0])
        self.assertNotIn('arm-1 ', errors[0])
        self.assertFalse(any('mean' in k or 'average' in k for k in upright))
        # The side pose that rescues arm-4 exposes arm-3 instead.
        self.assertEqual(table['poses'][2]['conflicts'], ['arm-3 tension crosses layers (1.00)'])

    def test_no_viable_pose_surfaces_conflict_and_split(self):
        record = self.four_arms()
        record['poses'][1].update(feasible=False, reason='Needs support inside all four slots')
        errors = preflight(record)[0]
        conflict = next(e for e in errors if 'no pose is free of conflicts' in e)
        for text in ('upright: arm-4 tension crosses layers (1.00)', 'tilt: infeasible: Needs support inside all four slots',
                     'side: arm-3 tension crosses layers (1.00)', 'Compare a split', 'standard fastener'):
            self.assertIn(text, conflict)
        record['split'] = dict(decision='one_piece', reason='Synthetic', options=[dict(
            name='clip and sleeve', joint='bayonet', fit='unverified sliding fit', load_path='hook into sleeve wall',
            access='from the rear', replacement='clip alone')])
        errors = preflight(record)[0]
        self.assertFalse(any('no pose is free of conflicts' in e for e in errors))
        # A recorded comparison never clears the remaining tension risk.
        self.assertTrue(any('arm-4 root tension crosses layers' in e and 'Pose side lowers it to 0.00 but has its own conflict '
                            '(arm-3 tension crosses layers (1.00)). Compare a split' in e for e in errors))
        record['poses'][2].update(feasible=False, reason='Exceeds the build height')
        self.assertTrue(any('No listed pose lowers it. Compare a split' in e for e in preflight(record)[0]))
        record['poses'][2].update(feasible=True)
        del record['split']['options'][0]['joint']
        self.assertTrue(any('no pose is free of conflicts' in e for e in preflight(record)[0]))

    def test_shear_and_torsion_flagged_separately(self):
        record = snap_record()
        record['features'].append(dict(arm('boss-1'), kind='boss', failure=dict(
            mode='torsion', location='boss base', interface='layer plane under the boss')))
        record['features'][1]['loads'] = [load('boss-screw', 'installation')]
        errors, notices, table = preflight(record)
        self.assertEqual(errors, [])
        self.assertTrue(any('boss-1 torsion is outside the alignment indicator' in n for n in notices))
        self.assertNotIn('alignment', table['poses'][0]['features']['boss-1'])
        self.assertIn('boss-1 torsion outside the alignment indicator', table['poses'][2]['unassessed'])
        record['features'][1]['failure']['mode'] = 'unknown'
        self.assertTrue(any('boss-1 failure mode unknown' in e for e in preflight(record)[0]))


class Preflight(unittest.TestCase):
    def test_classification(self):
        self.assertTrue(preflight(dict(version=1, classification='pending'))[0])
        self.assertTrue(m.review(dict(schema=3), None, 'preflight')[0])
        self.assertEqual(preflight(dict(version=1, classification='decorative', exemption='Shelf ornament, carries no load'))[0], [])
        self.assertTrue(preflight(dict(version=1, classification='decorative', exemption='n/a'))[0])
        self.assertTrue(preflight(dict(version=2, classification='decorative', exemption='Shelf ornament, carries no load'))[0])
        clip = dict(schema=3, mechanics=dict(version=1, classification='decorative', exemption='Shelf ornament, carries no load'),
                    fit_plan=dict(kind='coupon', interfaces=[dict(name='Retaining clip', scale=1)]))
        self.assertIn('decorative exemption conflicts with a declared loaded feature', m.review(clip, None, 'preflight')[0])

    def test_malformed_records_hold_the_job(self):
        for change in (dict(features='arm'), dict(features=[5]), dict(poses=[5]), dict(poses='side'),
                       dict(selected=dict(pose=['side'])), dict(selected=dict(pose='side', controlling_load=[1], weakest={})),
                       dict(prior_failures=[dict(failure=[1])]), dict(function='hold'), dict(physical=[dict(feature='arm-1', loads=5)]),
                       dict(objects='part.stl'), dict(split=[1]), dict(status=None), dict(approach=[1]),
                       dict(approach=dict(approach(), options='screw'))):
            record = snap_record() | change
            # Fields a stage does not read yet may be ignored there. Nothing may crash or pass the final check.
            for stage in ('preflight', 'design', 'check'):
                with self.subTest(change=change, stage=stage):
                    errors = m.review(dict(schema=3, mechanics=record, sliced_file=5), lambda name: None, stage)[0]
                    self.assertTrue(errors or stage == 'preflight')
        for record in ([], 'functional', 5, dict(version=1, classification=['functional'])):
            self.assertTrue(m.review(dict(schema=3, mechanics=record), lambda name: None, 'check')[0])

    def test_legacy_reviews_stay_readable(self):
        self.assertEqual(m.review(dict(checks={}), None, 'check')[0], [])
        old = dict(schema=2, fit_plan=dict(kind='standalone', interfaces=[]))
        errors, notices, _ = m.review(old, None, 'check')
        self.assertEqual(errors, [])
        self.assertIn('Legacy review', notices[0])
        old['fit_plan'] = dict(kind='coupon', interfaces=[dict(name='Panel snap', scale=1)])
        self.assertEqual(m.review(old, None, 'design')[0], ['Panel snap needs a force and orientation record per docs/mechanics.md'])

    def test_unknowns_block_unless_exploratory(self):
        record = snap_record()
        record['features'][0]['loads'][0].update(magnitude='unknown', source='unknown')
        record['function']['environment'] = 'unknown'
        del record['selected']
        errors, notices, _ = preflight(record)
        self.assertTrue(any('arm-1-insert unknown' in e and 'magnitude or displacement with units' in e for e in errors))
        self.assertIn('environment unknown', errors)
        self.assertTrue(any('select a provisional pose' in e for e in errors))
        record['status'] = 'exploratory'
        self.assertEqual(preflight(record)[0], ['exploratory design needs the experiment that will resolve it'])
        record['experiment'] = 'Insertion coupon in three poses'
        errors, notices, _ = preflight(record)
        self.assertEqual(errors, [])
        self.assertTrue(any('Not production ready' in n for n in notices))
        self.assertTrue(any('magnitude or displacement' in n for n in notices))

    def test_ranges_and_missing_cases(self):
        record = snap_record()
        record['features'][0]['loads'][0]['magnitude'] = dict(range=[5, 15], unit='N', basis='hand push estimate')
        self.assertEqual(preflight(record)[0], [])
        record['features'][0]['loads'][0]['magnitude'] = dict(range=[5, 15], unit='N')
        self.assertTrue(preflight(record)[0])
        record = snap_record()
        del record['features'][0]['loads'][1]
        self.assertTrue(any('arm-1 needs load cases for retention' in e for e in preflight(record)[0]))
        # Marking everything non-critical must not empty the review.
        record = snap_record()
        for row in record['features'][0]['loads']:
            row['critical'] = False
        self.assertIn('arm-1 needs at least one critical load case', preflight(record)[0])
        record['features'][0]['critical'] = False
        self.assertTrue(any('needs at least one critical feature' in e for e in preflight(record)[0]))

    def test_thirty_approaches(self):
        self.assertEqual(len(APPROACHES), 30)
        with tempfile.TemporaryDirectory() as tmp:
            m.history(Path(tmp), dict(FAILED))
            for label, change, held, *earlier in APPROACHES:
                with self.subTest(label):
                    errors, notices = approach_case(change, Path(tmp) if earlier else None)
                    self.assertEqual(len(errors), len(held), errors)
                    for error, reason in zip(errors, held):
                        self.assertIn(reason, error)
        # Exploratory work is held like any other until someone has compared and argued. Its other unknowns stay notes.
        def explore(record):
            record.update(status='exploratory', experiment='Insertion coupon')
            record['function']['environment'] = 'unknown'
        for change, reason in ((doubts(), 'no recorded critique'), (doubts(dict(CRITIQUE, favours='current')), ARGUE),
                               (field(decision='eliminate'), 'chose to do without the feature'),
                               (lambda r: r.update(approach='A snap is obviously best'), 'Restate what the assembly must do')):
            errors, notices = approach_case(lambda r: (explore(r), change(r)))
            self.assertEqual(len(errors), 1)
            self.assertIn(reason, errors[0])
            self.assertIn('environment unknown', notices)

    def test_roles_show_conflicting_jobs(self):
        record = snap_record()
        self.assertFalse(any('must flex' in n for n in preflight(record)[1]))
        for roles in (None, [], ['grip'], 'move'):
            record['features'][0]['roles'] = roles
            self.assertEqual(preflight(record)[0], ['arm-1 needs its roles among locate, carry, move, retain'])
        # A feature that must be compliant and stiff at once is a cue to separate the jobs.
        record['features'][0]['roles'] = ['locate', 'move', 'retain']
        errors, notices, _ = preflight(record)
        self.assertEqual(errors, [])
        self.assertTrue(any('arm-1 must flex and also locate' in n and 'separate parts or materials' in n for n in notices))

    def test_planner_names_the_evidence(self):
        plan = quality.plan('A replacement clip that snaps into a panel')
        self.assertEqual(plan['mechanics']['function_hint'], 'functional')
        self.assertIn('python3 workflow.py preflight JOB', plan['mechanics']['preflight'])
        self.assertIn('root tension', plan['checks']['flex']['choice'])
        self.assertEqual(quality.plan('A small desk ornament')['mechanics']['function_hint'], 'unclassified')

    def test_cli_and_client_preflight_agree(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'record.json'
            for record in (snap_record('side'), snap_record('upright')):
                path.write_text(json.dumps(record))
                out = io.StringIO()
                with contextlib.redirect_stdout(out), patch('dtp.paths.ROOT', Path(tmp)), patch.object(client_bridge, 'ROOT', Path(tmp)):
                    code = m.main(['preflight', str(path)])
                    tool = client_bridge.call('dtp_mechanics', dict(action='preflight', record=record))
                self.assertEqual(json.loads(out.getvalue()), json.loads(tool[0]['text']))
                self.assertEqual(code, int(record['selected']['pose'] == 'upright'))
        example = json.loads((Path(__file__).resolve().parents[1]/'docs/mechanics-example.json').read_text())
        self.assertEqual(preflight(example)[0], [])


class Job(unittest.TestCase):
    """A synthetic clip in its own job with a slice, previews and a matched physical trial."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'profile.example.json').write_text('{}')
        for module in (workflow, client_bridge):
            self.enterContext(patch.object(module, 'ROOT', self.root))
        self.job = self.make('clip-r2')

    def make(self, name, kind='assembly'):
        job = self.root/'jobs'/name
        workflow.init(job)
        (job/'part.stl').write_bytes(binary(box(10, 20, 30)))
        for file in ('sections.md', 'motion.md', 'trial.md', 'first.png', 'root.png', 'paths.md', 'compare.md'):
            (job/file).write_text('Synthetic fixture '+file)
        data = json.loads((job/'review.json').read_text())
        self.assertEqual((data['schema'], data['mechanics']), (3, dict(version=1, classification='pending')))
        interface = dict(name='Panel socket', scale=1, spec='brief.md', dimensions='resolved', result='passed', observation='trial.md')
        data.update(revision=name, plate='1', sliced_file=name+'.gcode.3mf',
                    fit_plan=dict(kind=kind, interfaces=[interface]), mechanics=snap_record('side'))
        for item in data['checks'].values():
            item.update(status='pass', evidence='brief.md')
        record = data['mechanics']
        record['binding'] = dict(material=MATERIAL, process=PROCESS)
        record['objects'] = [dict(name='part.stl', mesh='part.stl', sha256=workflow.digest(job/'part.stl'), pose='side',
                                  previews=dict(first_layer='first.png', root='root.png'),
                                  paths=dict(status='pass', evidence='paths.md'))]
        record['physical'] = [dict(id='trial-1', feature='arm-1', loads=['arm-1-insert', 'arm-1-hold'], result='passed',
                                   observation='trial.md', sha256=workflow.digest(job/'trial.md'), alignment=0,
                                   material=MATERIAL, process=PROCESS, section=dict(SECTION), travel_mm=.9,
                                   checks=dict(force='passed', recovery='passed', retention='passed'))]
        (job/'review.json').write_text(json.dumps(data))
        archive(job/data['sliced_file'], [('part.stl', m.rotation([1, 0, 0], 90), {})])
        return job

    def read(self, job=None):
        return json.loads(((job or self.job)/'review.json').read_text())

    def run_gate(self, change=None, stage='check', job=None, bind=True, table=True):
        """Apply a change to the review, refresh hashes like a reviewer would, then run the gate."""
        job = job or self.job
        data = self.read(job)
        if change:
            change(data, data['mechanics'])
        # Geometry screening has its own tests. Record a manual screen for each current mesh.
        data['manual_screens'] = {p.name: dict(sha256=workflow.digest(p), status='reviewed', evidence='brief.md', reason='fixture')
                                  for p in job.glob('*.stl')}
        if bind:
            data['sha256'] = workflow.digest(job/data['sliced_file'])
            data['mechanics'].setdefault('binding', {})['slice_sha256'] = data['sha256']
        (job/'review.json').write_text(json.dumps(data))
        if table:
            m.write_report(self.root, job.name)
        return workflow.check(job, stage=stage)

    def test_matched_assembly_passes_every_stage(self):
        for stage in ('preflight', 'design', 'check'):
            self.assertEqual(self.run_gate(stage=stage), [], stage)
        table = (self.job/'mechanics/table.md').read_text()
        self.assertIn('| side |', table)
        self.assertIn('**Controlling load** — arm-1-insert', table)
        self.assertIn('<svg', (self.job/'mechanics/loads.svg').read_text())
        result = workflow.report(self.job, 'check')
        self.assertTrue(result['complete'])
        self.assertFalse(result['print_ready'] or result['authorization'])

    def test_failing_assembly_gives_actionable_reasons(self):
        def unsuitable(data, record):
            record['selected'] = snap_record('upright')['selected']
            record['objects'][0]['pose'] = 'upright'
            record.pop('physical', None)
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', m.IDENTITY, {})])
        errors = self.run_gate(unsuitable)
        for text in ('arm-1 root tension crosses layers in pose upright (alignment 1.00). Pose side lowers it to 0.00',
                     'arm-1 arm-1-insert needs a matching passed physical trial',
                     'arm-1 arm-1-hold needs a matching passed physical trial',
                     'arm-1 needs insertion force, recovery and retention checked separately in a matching trial'):
            self.assertTrue(any(text in e for e in errors), text)
        # The slice itself is clean and every generic check passes. The orientation still blocks release.
        self.assertFalse(set(errors) & set(workflow.CHECKS))
        self.assertNotIn('missing or changed slice', errors)
        self.assertTrue(self.run_gate(unsuitable, stage='design'))

    def test_clean_coupon_of_a_risky_pose_stays_reviewable(self):
        def coupon(data, record):
            data['fit_plan'] = dict(kind='coupon', interfaces=[dict(name='Panel socket', scale=1, spec='brief.md')])
            record['selected'] = snap_record('upright')['selected']
            record['objects'][0]['pose'] = 'upright'
            record.pop('physical', None)
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', m.IDENTITY, {})])
        for stage in ('design', 'check'):
            self.assertEqual(self.run_gate(coupon, stage=stage), [])
        result = workflow.report(self.job, 'check')
        self.assertEqual(result['scope'], 'coupon trial only')
        self.assertTrue(any('arm-1 root tension crosses layers' in n for n in result['notices']))

    def test_larger_variant_cannot_inherit_a_smaller_pass(self):
        def smaller(data, record):
            record['physical'][0]['travel_mm'] = .3
        errors = self.run_gate(smaller)
        self.assertTrue(any('tested travel below the required 0.90 mm' in e for e in errors))
        self.assertTrue(any('insertion force, recovery and retention' in e for e in errors))

        def room(data, record):
            record['features'][0]['motion']['clearance_mm'] = 1.0
        self.assertTrue(any('tested travel below' in e for e in self.run_gate(room)))

        def tight(data, record):
            record['physical'][0]['travel_mm'] = .9
            record['features'][0]['motion']['clearance_mm'] = .5
        self.assertTrue(any('geometric clearance insufficient for 0.90 mm travel' in e for e in self.run_gate(tight)))

        # An arm that stays deflected in service carries a sustained load. Fitting once says nothing about it.
        def seated(data, record):
            record['features'][0]['motion'].update(clearance_mm=1, seated_span_mm=9.2)
        self.assertEqual(self.run_gate(seated), ['arm-1 stays deflected when seated. Add a critical sustained load case'])
        self.assertTrue(any('stays deflected 0.10 mm per side when seated' in n for n in workflow.report(self.job)['notices']))

    def test_the_trial_must_match_the_claim(self):
        self.assertEqual(self.run_gate(), [])
        notices = workflow.report(self.job)['notices']
        self.assertTrue(any(n.startswith('Passed trials show fit under the tested conditions for arm-1-insert, arm-1-hold') for n in notices))

        def lasting(case, **exposure):
            def change(data, record):
                record['features'][0]['loads'][2:] = [load('arm-1-life', case)]
                record['physical'][0]['loads'] = ['arm-1-insert', 'arm-1-hold', 'arm-1-life']
                record['physical'][0]['exposure'] = exposure
            return change
        for case, short, full in (('repeated', dict(hours=5), dict(cycles=50)),
                                  ('sustained', dict(hours=72), dict(hours=72, temperature_c=-5)),
                                  ('sustained', dict(cycles=50, temperature_c=40), dict(hours=.5, temperature_c=40))):
            with self.subTest(case=case, short=short):
                errors = self.run_gate(lasting(case, **short))
                self.assertEqual(len(errors), 1)
                self.assertIn(f'arm-1 arm-1-life is a {case} load. A trial that fits shows fit under the tested conditions only', errors[0])
                self.assertEqual(self.run_gate(lasting(case, **full)), [])
        self.assertTrue(self.run_gate(lasting('repeated', cycles=0)))
        self.assertEqual(self.run_gate(lasting('repeated', cycles=50)), [])
        # Insertion force, recovery and retention are separate observations.
        for key in m.TRIAL_CHECKS:
            errors = self.run_gate(lambda d, r: r['physical'][0].update(checks=dict.fromkeys(set(m.TRIAL_CHECKS)-{key}, 'passed')))
            self.assertEqual(errors, ['arm-1 needs insertion force, recovery and retention checked separately in a matching trial'])

    def test_travel_is_followed_along_the_whole_arm(self):
        def hook(contact, tip, tip_clearance=None):
            def change(data, record):
                record['features'][0]['motion'].update(contact_mm=contact, tip_mm=tip, tip_clearance_mm=tip_clearance)
            return change
        # The contact point moves 0.90 mm and has room. The tip beyond it moves 2.5 times as far.
        self.assertEqual(self.run_gate(hook(6, 12, 2), stage='design'),
                         ['arm-1 tip clearance insufficient for 2.25 mm tip travel. The tip can run out of room before the contact point has moved 0.90 mm'])
        self.assertTrue(any('tip clearance unknown' in e for e in self.run_gate(hook(6, 12), stage='design')))
        self.assertEqual(self.run_gate(hook(6, 12, 2.25), stage='design'), [])
        self.assertEqual(self.run_gate(hook(12, 12), stage='design'), [])

        def unstated(data, record):
            for key in ('contact_mm', 'tip_mm', 'tip_clearance_mm'):
                del record['features'][0]['motion'][key]
        errors = self.run_gate(unstated, stage='design')
        self.assertEqual(errors, ['arm-1 needs the distances from the root to the contact point and to the free tip to follow the whole arm'])

    def test_declared_snap_travel_must_cover_the_spans(self):
        def declare(data, record):
            data['fit_plan']['interfaces'].append(dict(name='Panel snap', snap=dict(
                travel_mm=.3, available_mm=1, root_thickness=dict(cad_mm=2.0))))
            record['features'][0]['interface'] = 'Panel snap'
        errors = self.run_gate(declare, stage='design')
        self.assertIn('arm-1 declared snap travel 0.30 mm is below the 0.90 mm derived from the spans', errors)
        self.assertIn('arm-1 root_thickness disagrees with the snap section record', errors)

    def test_stale_and_escaping_evidence(self):
        self.assertEqual(self.run_gate(), [])
        (self.job/'trial.md').write_text('Edited after the trial was recorded')
        errors = self.run_gate()
        self.assertTrue(any('observation missing or changed since it was recorded' in e for e in errors))
        (self.root/'outside.md').write_text('Evidence outside the job')
        (self.job/'link.md').symlink_to(self.root/'outside.md')
        for path in ('../../outside.md', str(self.root/'outside.md'), 'link.md'):
            def escape(data, record):
                record['physical'][0].update(observation=path, sha256=workflow.digest(self.root/'outside.md'))
            self.assertTrue(any('observation missing or changed' in e for e in self.run_gate(escape)), path)

    def test_changed_pose_mesh_material_and_slice(self):
        def other_pose(data, record):
            record['objects'][0]['pose'] = 'tilt'
        errors = self.run_gate(other_pose)
        self.assertIn('part.stl instance 1 is sliced 45° away from its selected pose tilt', errors)
        self.assertTrue(any('pose differs' in e for e in errors))
        self.assertEqual(self.run_gate(lambda d, r: r['objects'][0].update(pose='side')), [])

        (self.job/'part.stl').write_bytes(binary(box(10, 20, 31)))
        self.assertIn('part.stl needs its matching part mesh', self.run_gate())
        self.assertIn('part.stl needs its matching part mesh', self.run_gate(stage='design'))
        (self.job/'part.stl').write_bytes(binary(box(10, 20, 30)))

        def material(data, record):
            record['binding']['material'] = 'Synthetic PETG'
        errors = self.run_gate(material)
        self.assertIn('bound material or process differs from the slice', errors)
        self.assertTrue(any('material differs' in e for e in errors))
        self.run_gate(lambda d, r: r['binding'].update(material=MATERIAL, process='Synthetic 0.12 mm'))
        self.assertTrue(any('process differs' in e for e in workflow.check(self.job)))
        self.assertEqual(self.run_gate(lambda d, r: r['binding'].update(process=PROCESS)), [])

        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', m.rotation([1, 0, 0], 90), {})], material='Synthetic PETG')
        self.assertIn('missing or changed slice', self.run_gate(bind=False))
        # Updating the review digest alone leaves the mechanics binding on the old slice.
        fresh = workflow.digest(self.job/'clip-r2.gcode.3mf')
        self.assertIn('mechanics binding does not match this slice', self.run_gate(lambda d, r: d.update(sha256=fresh), bind=False))
        self.assertIn('bound material or process differs from the slice', self.run_gate())

    def test_missing_previews_and_unknown_transforms(self):
        def no_views(data, record):
            del record['objects'][0]['previews']['root']
        self.assertIn('part.stl needs first-layer and root path previews from this slice', self.run_gate(no_views))

        def pending(data, record):
            record['objects'][0]['previews']['root'] = 'root.png'
            record['objects'][0]['paths']['status'] = 'pending'
        self.assertIn('part.stl path review at roots seams walls supports and first layer is pending', self.run_gate(pending))
        self.run_gate(lambda d, r: r['objects'][0]['paths'].update(status='pass'))
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', m.rotation([1, 0, 0], 90), {})], scale=1.02)
        self.assertIn('part.stl instance 1 has an unknown transform. Pose review stays pending', self.run_gate())
        raw = self.job/'clip-r2.gcode'
        raw.write_text('G1 X1 Y1 E1\n')
        errors = self.run_gate(lambda d, r: d.update(sliced_file=raw.name))
        self.assertIn('object transforms unknown in this slice. Pose review stays pending', errors)

    def shared(self, clip, sleeve, **extra):
        def two(data, record):
            record['objects'][1:] = [dict(name='sleeve.stl', mesh='sleeve.stl', sha256=workflow.digest(self.job/'sleeve.stl'),
                                          pose='upright', previews=dict(first_layer='first.png', root='root.png'),
                                          paths=dict(status='pass', evidence='paths.md'), **extra)]
            record['features'][0]['object'] = 'part.stl'
        (self.job/'sleeve.stl').write_bytes(binary(box(12, 12, 8)))
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', clip, {}), ('sleeve.stl', sleeve, extra.get('overrides', {}))])
        return self.run_gate(two)

    def test_shared_plate_checks_each_object(self):
        side = m.rotation([1, 0, 0], 90)
        self.assertEqual(self.shared(side, m.IDENTITY), [])
        # Arrangement roll about the bed normal is not a pose change.
        self.assertEqual(self.shared(m.compose(m.rotation([0, 0, 1], 33), side), m.rotation([0, 0, 1], 90)), [])
        swapped = self.shared(m.IDENTITY, side)
        self.assertIn('part.stl instance 1 is sliced 90° away from its selected pose side', swapped)
        self.assertIn('sleeve.stl instance 1 is sliced 90° away from its selected pose upright', swapped)
        one = self.shared(side, m.rotation([0, 1, 0], 45))
        self.assertEqual(one, ['sleeve.stl instance 1 is sliced 45° away from its selected pose upright'])
        self.assertIn('part.stl instance 1 is sliced 180° away from its selected pose side',
                      self.shared(m.rotation([1, 0, 0], -90), m.IDENTITY))
        self.assertEqual(self.shared(side, m.IDENTITY, overrides=dict(wall_loops='4')), [])
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', side, {}), ('sleeve.stl', m.IDENTITY, dict(wall_loops='2'))])
        self.assertIn('sleeve.stl instance 1 object process differs from the record', self.run_gate())
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', side, {}), ('sleeve.stl', m.IDENTITY, dict(wall_loops='4')),
                                               ('extra.stl', m.IDENTITY, {})])
        self.assertIn('unreviewed object on the plate — extra.stl', self.run_gate())

    def test_duplicates_and_rotated_exports(self):
        side = m.rotation([1, 0, 0], 90)
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', side, {}), ('part.stl', side, {})])
        self.assertIn('part.stl expected 1 placed but the slice has 2', self.run_gate())
        self.assertEqual(self.run_gate(lambda d, r: r['objects'][0].update(count=2)), [])
        archive(self.job/'clip-r2.gcode.3mf', [('part.stl', side, {}), ('part.stl', m.IDENTITY, {})])
        self.assertEqual(self.run_gate(), ['part.stl instance 2 is sliced 90° away from its selected pose side'])

        # An export already turned onto its side carries an identity transform in the slice.
        turned = [tuple(tuple(m.dot(row, p) for row in side) for p in tri) for tri in box(10, 20, 30)]
        (self.job/'part-side.stl').write_bytes(binary(turned))

        def exported(data, record):
            record['objects'][0].update(name='part-side.stl', count=1, export='part-side.stl', export_rotation=side,
                                        export_sha256=workflow.digest(self.job/'part-side.stl'))
        archive(self.job/'clip-r2.gcode.3mf', [('part-side.stl', m.IDENTITY, {})])
        self.assertEqual(self.run_gate(exported), [])
        archive(self.job/'clip-r2.gcode.3mf', [('part-side.stl', side, {})])
        self.assertIn('part-side.stl instance 1 is sliced 90° away from its selected pose side', self.run_gate())
        wrong = self.run_gate(lambda d, r: r['objects'][0].update(export_rotation=m.rotation([0, 1, 0], 90)), stage='design')
        self.assertIn('part-side.stl rotated export does not match its part mesh and recorded rotation', wrong)

    def test_stale_table_and_exploratory_full_part(self):
        self.assertEqual(self.run_gate(), [])

        def edit(data, record):
            record['features'][0]['loads'][0]['magnitude'] = dict(value=1.2, unit='mm')
        errors = self.run_gate(edit, table=False, stage='design')
        self.assertEqual(errors, ['missing or stale pose comparison table and load diagram. Run python3 -m dtp mechanics report JOB'])
        self.assertEqual(self.run_gate(stage='design'), [])
        (self.job/'mechanics/loads.svg').write_text('<svg/>')
        self.assertTrue(workflow.check(self.job, stage='design'))

        def explore(data, record):
            record.update(status='exploratory', experiment='Three-pose insertion coupon')
            record['features'][0]['loads'][0]['magnitude'] = 'unknown'
        self.assertEqual(self.run_gate(explore, stage='design'), [])
        self.assertIn('exploratory design cannot pass full-part review', self.run_gate())
        self.run_gate(lambda d, r: d['fit_plan'].update(kind='coupon'))
        self.assertEqual(workflow.check(self.job), [])

    def test_exception_is_scoped_and_never_a_pass(self):
        def excepted(data, record):
            del record['physical']
            record['exceptions'] = [dict(revision='clip-r2', plate='1', sha256=workflow.digest(self.job/'clip-r2.gcode.3mf'),
                                         reason='User accepted an untested prototype', evidence='compare.md')]
        errors = self.run_gate(excepted)
        self.assertTrue(any('needs a matching passed physical trial' in e for e in errors))
        result = workflow.report(self.job)
        self.assertFalse(result['complete'])
        self.assertTrue(any('Missing or failed evidence stays missing' in n for n in result['notices']))
        errors = self.run_gate(lambda d, r: r['exceptions'][0].update(revision='clip-r1'))
        self.assertIn('recorded exception does not match this revision plate and slice', errors)

    def test_failure_teaches_similar_features_in_any_part(self):
        self.assertEqual(self.run_gate(), [])
        result = m.record_failure(self.root, 'clip-r2', 'arm-1',
                                  ['Arm broke on first insertion', 'Fracture flush along a layer at the flange'],
                                  ['Root bending opened a layer interface'])
        note = (self.job/result['observation']).read_text()
        self.assertLess(note.index('Fracture flush'), note.index('## Possible causes, unverified'))
        self.assertGreater(note.index('Root bending'), note.index('## Possible causes, unverified'))
        errors = workflow.check(self.job)
        for text in ('approval invalidated — arm-1 failed a physical trial (failure 1). Start a separate revision',
                     'arm-1 failed physical trial', 'fit', 'manufacturing'):
            self.assertIn(text, errors)
        row, = m.history(self.root, kind='latch')
        self.assertEqual((row['kind'], row['alignment'], row['material'], row['travel_mm'], row['source']),
                         ('snap', 0, MATERIAL, .9, 'clip-r2'))
        # Closed-form cantilever strain 1.5 t d / L^2. Doubling the travel doubles it.
        self.assertAlmostEqual(row['strain'], 1.5*1.6*.9/12**2, places=5)
        self.assertAlmostEqual(m.strain(SECTION, 1.8), 2*m.strain(SECTION, .9), places=5)
        self.assertIsNone(m.strain({}, .9))
        self.assertEqual(row['hypotheses'], ['Root bending opened a layer interface'])
        self.assertEqual(m.history(self.root, kind='boss'), [])
        self.assertEqual(m.history(self.root, kind='other'), [])

        # An unrelated part with a similar feature is held until the failure is compared. The source part is never named.
        repeat = self.make('door-latch')
        errors = self.run_gate(job=repeat, stage='preflight')
        self.assertEqual(errors, ['earlier snap failure 1 under similar conditions needs a comparison and what changed (arm-1)'])
        notices = workflow.report(repeat, 'preflight')['notices']
        self.assertTrue(any(n.startswith(f'Earlier snap failure 1 in {MATERIAL} at alignment 0, strain 0.015 — observed: Arm broke') for n in notices))
        self.assertNotIn('clip-r2', ' '.join(errors+notices))
        # Renaming the source job changes nothing. No lookup depends on which part failed.
        with closing(sqlite3.connect(self.root/'local/calibration.sqlite3')) as conn, conn:
            conn.execute("UPDATE learnings SET source='renamed'")
        self.assertEqual(workflow.report(repeat, 'preflight')['notices'], notices)
        # A feature of another type, or one bent to well under the failed strain, is a different condition.
        self.assertEqual(self.run_gate(lambda d, r: r['features'][0].update(kind='boss'), job=repeat, stage='preflight'), [])
        mild = self.run_gate(lambda d, r: r['features'][0].update(kind='snap', motion=dict(opening_mm=9, hook_span_mm=9.6, seated_span_mm=9, clearance_mm=1, contact_mm=12, tip_mm=12)),
                             job=repeat, stage='design')
        self.assertFalse(any('earlier snap failure' in e for e in mild))
        self.run_gate(lambda d, r: r['features'][0]['motion'].update(hook_span_mm=10.8), job=repeat, stage='preflight')

        def cite(changed, trial=True):
            def change(data, record):
                record['prior_failures'] = [dict(failure=1, comparison='compare.md', changed=changed,
                                                 explanation='Compared section, load direction, travel and pose')]
                record['approach']['doubts'] = [dict(CRITIQUE), dict(failure=1, doubt='An arm like this cracked at its root', settled_by='change',
                                                                     response='Compared a screw and a separate retainer. Kept the arm with a longer bend')]
                if not trial:
                    record.pop('physical', None)
            return change
        self.assertTrue(self.run_gate(cite(['colour']), job=repeat, stage='design'))
        self.assertEqual(self.run_gate(cite(['geometry', 'pose']), job=repeat), [])
        missing = self.run_gate(lambda d, r: r['prior_failures'][0].update(comparison='absent.md'), job=repeat)
        self.assertTrue(any('earlier snap failure 1' in e for e in missing))
        # Naming a new material clears nothing. Only a matched physical pass in the new condition does.
        self.assertEqual(self.run_gate(cite(['material']), job=repeat), [])
        errors = self.run_gate(cite(['material'], trial=False), job=repeat, stage='design')
        self.assertTrue(any('a different material or process alone does not clear failure 1' in e for e in errors))
        self.assertTrue(self.run_gate(cite(['material', 'process'], trial=False), job=repeat, stage='preflight'))

        # A coupon that changes only the material is the experiment, so it stays reviewable.
        coupon = self.make('clip-coupon', kind='coupon')

        def trial(data, record):
            data['fit_plan']['interfaces'] = [dict(name='Panel socket', scale=1, spec='brief.md')]
            cite(['material'], trial=False)(data, record)
        for stage in ('preflight', 'design', 'check'):
            self.assertEqual(self.run_gate(trial, job=coupon, stage=stage), [])
        # The first failure already reopens the approach, coupons included. Comparing sections alone is not enough.
        third = self.make('third')
        cited = [dict(failure=1, comparison='compare.md', changed=['geometry'], explanation='Compared sections and travel')]
        reopen = ['earlier snap failure 1 under similar conditions reopens the approach. Answer it as a doubt in the approach comparison']
        for job in (third, coupon):
            self.assertEqual(self.run_gate(lambda d, r: (r.update(prior_failures=cited), r['approach'].update(doubts=[dict(CRITIQUE)])),
                                           job=job, stage='preflight'), reopen)
        unanswered = self.run_gate(lambda d, r: r['approach'].update(doubts=[dict(CRITIQUE), dict(failure=1, doubt='An arm like this cracked')]),
                                   job=third, stage='preflight')
        self.assertEqual(len(unanswered), 2)
        self.assertEqual(self.run_gate(lambda d, r: r['approach']['doubts'][1].update(response='Compared a screw. Kept the arm, longer bend',
                                                                                    settled_by='change'), job=third, stage='preflight'), [])
        # Well below the failed strain the conditions differ and nothing is reopened. Strain needs the measured spans.
        self.assertEqual(self.run_gate(lambda d, r: (r['approach'].update(doubts=[dict(CRITIQUE)]), r.pop('prior_failures'),
                                                     r['features'][0]['motion'].update(hook_span_mm=9.6)), job=third, stage='design'), [])
        with self.assertRaises(ValueError):
            m.record_failure(self.root, 'door-latch', 'arm-9', ['Observed'])
        with self.assertRaises(ValueError):
            m.record_failure(self.root, 'door-latch', 'arm-1', [])

    def test_cli_and_client_gates_agree(self):
        self.run_gate()
        for stage in ('preflight', 'design', 'check'):
            tool = json.loads(client_bridge.call('dtp_review', dict(job='clip-r2', stage=stage))[0]['text'])
            self.assertEqual(tool, workflow.report(self.job, stage))
            self.assertTrue(tool['complete'])
        self.run_gate(lambda d, r: r.pop('physical'))
        tool = json.loads(client_bridge.call('dtp_review', dict(job='clip-r2', stage='check'))[0]['text'])
        self.assertEqual(tool['errors'], workflow.check(self.job))
        self.assertTrue(tool['errors'])
        names = {t['name'] for t in client_bridge.TOOLS}
        self.assertTrue({'dtp_review', 'dtp_mechanics'} <= names)
        with self.assertRaises(ValueError):
            client_bridge.call('dtp_review', dict(job='../clip-r2', stage='check'))
        with self.assertRaises(ValueError):
            client_bridge.call('dtp_mechanics', dict(action='snap', opening=9, span=10.8, job='clip-r2'))
        listed = json.loads(client_bridge.call('dtp_mechanics', dict(action='failures'))[0]['text'])
        self.assertEqual(listed, [])
        table = json.loads(client_bridge.call('dtp_mechanics', dict(action='report', job='clip-r2'))[0]['text'])
        self.assertEqual(table['conflict_free'], ['tilt', 'side'])

    def test_decorative_and_pending_jobs(self):
        def ornament(data, record):
            data['fit_plan'] = dict(kind='standalone', interfaces=[])
            data['mechanics'] = dict(version=1, classification='decorative', exemption='Shelf ornament, carries no load')
        for stage in ('preflight', 'design', 'check'):
            self.assertEqual(self.run_gate(ornament, table=False, stage=stage), [])
        data = self.read()
        data['mechanics'] = dict(version=1, classification='pending')
        (self.job/'review.json').write_text(json.dumps(data))
        self.assertEqual(workflow.check(self.job, stage='preflight'),
                         ['classify the part as functional or decorative before CAD (function pending)'])
        self.assertIn('classify the part as functional or decorative before CAD (function pending)', workflow.check(self.job))


@unittest.skipUnless(improve, 'optional preview environment')
class Study(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'profile.example.json').write_text('{}')
        for module in (workflow, screen, improve):
            self.enterContext(patch.object(module, 'ROOT', self.root))
        self.folder = self.root/'jobs/source'
        self.folder.mkdir(parents=True)
        (self.folder/'model.stl').write_bytes(binary(box(2, 3, 5)))

    def record(self, axis):
        record = snap_record()
        record['features'] = [arm('arm-1', axis)]
        (self.folder/'review.json').write_text(json.dumps(dict(checks={}, mechanics=record)))

    def test_geometric_favourite_cannot_hide_a_tensile_conflict(self):
        # The largest face of this cuboid goes down with X up. An arm pulling along X then crosses layers.
        self.record((1, 0, 0))
        result = improve.run('conflict', source='source')
        self.assertEqual(result['status'], 'conflict')
        self.assertNotIn('preferred', result)
        self.assertIn('arm-1 tension crosses layers (1.00)', result['reason'])
        tilted = result['mechanics']['candidates']['tilt 45° about Y']
        self.assertTrue(tilted['needs_support'] and not tilted['exported'])
        self.assertEqual(tilted['features']['arm-1']['flag'], 'partial')
        self.assertIn('needs supports, not exported', (self.root/'jobs/conflict/report.md').read_text())

    def test_compatible_pose_keeps_the_geometric_result(self):
        self.record((0, 0, 1))
        result = improve.run('fine', source='source')
        self.assertEqual(result['status'], 'compared')
        self.assertEqual(len(result['preferred']), 2)
        self.assertEqual(result['mechanics']['candidates']['fine-original']['conflicts'],
                         ['arm-1 tension crosses layers (1.00)'])
        (self.folder/'review.json').write_text('{"checks":{}}')
        self.assertNotIn('mechanics', improve.run('plain', source='source'))


if __name__ == '__main__':
    unittest.main()
