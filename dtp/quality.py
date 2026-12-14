"""Offline design advice. The assistant resolves intent, the reviewer supplies evidence."""
from . import drying, mechanics
import math
import re

PRUSA = 'https://help.prusa3d.com/article/'
GITHUB = 'https://github.com/'
SOURCES = {
    'ams': drying.SPEC,
    'design': GITHUB + 'wilsonwaters/3d-printing',
    'measure': GITHUB + 'mfranzon/print3d',
    'preflight': GITHUB + 'heyixuan2/bambu-studio-ai',
    'history': GITHUB + 'TrillyD13/3d-printing-skill',
    'bambu': GITHUB + 'DMontgomery40/bambu-printer-mcp',
    'geometry': PRUSA + 'modeling-with-3d-printing-in-mind_164135',
    'seam': PRUSA + 'seam-position_151069',
    'layers': PRUSA + 'layers-and-perimeters_1748',
    'ironing': PRUSA + 'ironing_177488',
    'adaptive': PRUSA + 'variable-layer-height-function_1750',
    'width': PRUSA + 'arachne-perimeter-generator_352769',
    'warp': PRUSA + 'warping_2011',
    'strings': PRUSA + 'stringing-and-oozing_1805',
    'ringing': PRUSA + 'ghosting_1801',
    'style': 'Project design preference, confirm against the brief and matched views',
}


def rule(choice, reason, verify, sources):
    return dict(choice=choice, reason=reason, verify=verify, sources=sources.split())


# Always address finish, even if the request contains no quality adjectives.
BASE = {
    'conditioning': rule(
        'For AMS 2 Pro use dtp_drying with all four slots, grade-specific settings and spool ratings.',
        'Air RH alone cannot establish filament moisture. The chamber heats every loaded spool.',
        'Check storage, prior drying and the 65 °C limit. Keep the printer idle for planned trials.',
        'ams'),
    'form': rule(
        'Mark the normal viewing direction, touch edges, protected interfaces and hidden faces. '
        'Align reveals and repeated gaps. Try a consistent radius family and a simpler silhouette.',
        'Small irregularities stand out on repeated features. Rounding can consume clearance.',
        'Compare matched front, side and hand-use views. Remeasure openings and edge clearance.',
        'style geometry'),
    'layer_support': rule(
        'Choose a bed face before CAD. Trace each outward step from the layer below. '
        'For a flange or boss, propose a taper into the barrel. For a ledge, compare a chamfer, '
        'reorientation or anchored bridge. Preserve seating faces, thickness, fit and motion.',
        'An abrupt shelf can start over air even on a closed mesh.',
        'Measure the rise and run, check space for added material, compare revisions and inspect sliced paths.',
        'geometry preflight'),
    'orientation': rule(
        'Compare a stable bed face with an orientation protecting the most visible face. '
        'Keep support contacts off show faces and out of blind pockets. Try a printable bevel '
        'or a split at a natural joint before adding inaccessible support.',
        'A clean front can cost an extra joint, a weaker load direction or a smaller footprint.',
        'Inspect first extrusion, opening direction, bridge anchors, support removal path and scars. '
        'Verify the actual plate texture is wanted before putting the show face down.',
        'design preflight geometry bambu'),
    'seams': rule(
        'Prefer a hidden return or rear corner for starts. Keep them away from touch and sliding tracks.',
        'Aligned starts can leave a visible ridge. Scattering them can mark the whole surface.',
        'Trace starts through changing sections in the slice. Inspect a sample under side lighting.',
        'seam'),
    'process': rule(
        'Filter materials by exposure, service temperature, time under load and finish. Start from '
        'the exact compatible installed preset. Inspect thin walls, shells, cooling, flow and outer '
        'wall speed transitions before tuning. Hold slicing if the setup is unresolved.',
        'A loaded spool may be unsuitable. A process change can change sheen, dimensions and bonding.',
        'Record grade, conditioning, nozzle, plate, overrides and mapping. Inspect warnings, widths, '
        'short layers and speed changes. Compare a physical sample for colour and gloss.',
        'preflight bambu layers'),
    'bed': rule(
        'Check the contact area and first-layer expansion at edges. Relieve a noncritical bottom '
        'edge if needed. Consider a removable brim for lifting risk, away from finished edges.',
        'Extra adhesion can leave cleanup marks or interfere with a mating edge.',
        'Compare the sliced footprint to the intended face and measure a trial base for flatness.',
        'warp geometry'),
}
EXTRA = {
    'pockets': rule(
        'Start with openings up, a common rim detail and reachable inside corners. Compare a '
        'bevel under any lip with a recessed grip. Keep fingers clear of dividers.',
        'An overhanging rim can trap support or narrow the usable opening.',
        'Measure clear width at the narrowest section and inspect rim starts and pocket floors.',
        'style design'),
    'flat': rule(
        'Compare the desired plate finish with a supported top skin. For an exposed flat top, '
        'inspect roof thickness and infill spans before trialling ironing on a small patch.',
        'Ironing costs time and may mar edges. It cannot replace missing roof support.',
        'Inspect the first roof and final skin. Compare edge definition and gloss on paired samples.',
        'layers ironing'),
    'curves': rule(
        'Compare rotation with locally finer layers on shallow slopes. Check the exported mesh first.',
        'Finer layers can reduce stepping but cannot repair a faceted outline.',
        'Compare mesh silhouette, sliced contours and time. Inspect transitions on a sample.',
        'adaptive geometry'),
    'load': rule(
        'Trace the force from contact to restraint. Find the likely fracture and its local tensile '
        'direction before choosing a bed face. Compare the current pose, a tilt near 45° and a side pose, '
        'then a blended root, a gusset and continuous shells before increasing bulk infill. Protect fastener access.',
        'A thick body can still split across layers at a narrow root. A sideways push on an arm '
        'pulls along the arm at its root. Sustained loads may cause creep.',
        'Establish load, lever arm, duration, temperature and acceptable movement. Inspect root paths '
        'and test the actual material and direction. Record loads and poses in the mechanics record '
        'and run workflow.py preflight. Escalate critical or unsupported load cases.',
        'design layers bambu'),
    'stand': rule(
        'Compare a low broad base with a compact weighted option only if extra parts are acceptable. '
        'Blend the contact saddle and route any joint away from the contact patch.',
        'The object can tip during removal even when the stand carries its static weight.',
        'Check loaded balance, removal direction, contact width and stability with the actual object.',
        'style design'),
    'fit': rule(
        'Lock hardware dimensions before resizing. Define whether each interface locates, slides '
        'or retains. Keep the full part on hold until critical measurements and trials are resolved.',
        'Uniform scaling changes bores and clearances. A matching outline alone misses interference.',
        'Check travel and remeasure each protected feature. Use a labelled full-scale coupon in '
        'the same orientation and process. Record physical observations separately.',
        'measure history bambu'),
    'flex': rule(
        'For replacement snaps measure root and hook width and thickness on named sections before CAD. Compare a longer compliant arm with a separate replaceable latch. Blend the root and '
        'limit overtravel. Choose layer direction from the root tension along each arm, not from the push direction. '
        'Derive inward travel per side from the opening and hook span.',
        'A first snap can succeed yet lose retention after repeated use or warm storage.',
        'Check forced opening, strain, release access and retention over the required cycles. '
        'Room to deflect does not show the arm recovers. '
        'Read fdm_flexures and test a representative coupon.',
        'bambu design'),
    'detail': rule(
        'Compare raised and recessed marks. Preserve stroke gaps and enclosed spaces. '
        'Before edits show a common-scale estimate from the job mesh per docs/previews.md.',
        'A narrow stroke can vanish or adjacent paths can close the inside of a letter.',
        'Check every critical stroke and gap in actual layers. Compare Classic and Arachne '
        'when requested. Verify readability at use distance on a sample.',
        'width layers'),
    'colour': rule(
        'Compare a face insert with a colour change at a shared height. Keep boundaries clear '
        'of support contacts. Check material compatibility before planning shared layers.',
        'Repeated changes can add waste and contamination. An insert adds fit and assembly work.',
        'Read fdm_multicolor. Inspect tool order, purge, tower space and AMS mapping. Test contrast.',
        'bambu'),
}
# English hints only. Clients can supply explicit topics in any combination.
HINTS = {
    'pockets': r'organiz\w*|organis\w*|trays?|bins?|pockets?|caddies|caddy',
    'flat': r'flat|tops?|lids?|signs?|plates?|nameplates?|coasters?|trays?|panels?',
    'curves': r'round\w*|curv\w*|domes?|spheres?|vases?|sculpt\w*|figurines?|headphones?',
    'load': r'load\w*|strong\w*|sturdy|robust|durable|brackets?|shelves|shelf|mount\w*|hooks?|clamps?|hangers?',
    'stand': r'stands?|headphones?',
    'fit': r'fit\w*|lids?|enclos\w*|screw\w*|hinge\w*|slide\w*|sliding|bearings?|magnets?|mount\w*|faceplates?|insert\w*',
    'flex': r'broken (?:tooth|teeth)|clips?|snap\w*|latch\w*|flex\w*|springs?|clamps?',
    'detail': r'labels?|text|letter\w*|names?|nameplates?|logos?|engrav\w*|emboss\w*|signs?|font\w*',
    'colour': r'multicolou?r\w*|(?:two|dual|multi|\d+)[ -]colou?rs?|ams',
}

# Each diagnostic is a discriminating observation followed by a single controlled trial.
DEFECTS = {
    'underside': ('rough underside|support scars?|sagging bridge', 'geometry',
                  'Map rough areas to unsupported paths, bridge anchors and support contact layers.',
                  'Compare a rotated section keeping the visible patch off supports. Recheck load direction.'),
    'sheen': ('gloss bands?|uneven gloss|inconsistent gloss|shiny bands?', 'bambu',
              'Compare the band height with speed and cooling transitions. Inspect under fixed lighting.',
              'Trial a consistent supported outer-wall speed on the same section and compare sheen.'),
    'tight': ('too tight|binding|jammed|does not fit', 'measure',
              'Measure the mating pair at the bed edge and above it to isolate first-layer expansion.',
              'For an isolated base flare compare one relieved edge on a full-scale coupon.'),
    'fracture': (r'split layers?|delamination|cracked root|weak mount|snapped(?!\s+(?:in|into|onto)\b)|broken (?:tooth|teeth|clips?|latch)', 'design',
                 'Locate the break relative to layer planes, shell gaps, restraints and sharp roots.',
                 'For a noncritical case compare a blended root under the same defined test. Hold use pending validation.'),
    'strings': ('stringing|wisps?|strings?', 'strings',
                'Check whether hairs span travel moves and verify spool storage.',
                'Repeat the same travel sample with a properly conditioned spool of the same grade.'),
    'lifting': (r'warp\w*|lifting|lifted corners?', 'warp',
                'Check corner lift versus a uniformly flared first layer. Confirm the plate and contact.',
                'Compare one corner sample with a removable brim, holding material and cooling fixed.'),
    'echoes': ('ringing|ghosting|ripples?', 'ringing',
               'Look for decaying echoes after a sharp corner rather than an aligned seam.',
               'Compare one lower outer-wall acceleration within the supported profile on the same corner.'),
    'roof': ('pillowing|rough top|sagging roof', 'layers',
             'Check whether pits follow unsupported infill spans on the first roof.',
             'Compare a thicker top shell on the same span before testing ironing.'),
    'ridge': ('z[ -]seam|seam scar|visible seam', 'seam',
              'Match the vertical marks to actual perimeter starts.',
              'Move starts to a hidden return and check the new location in preview.'),
    'lost_text': ('missing letters?|lost text|missing text|illegible', 'width',
                  'Compare stroke topology on the mesh with paths on the affected layers.',
                  'Compare one alternative wall generator on the same geometry if requested.'),
}


def plan(brief, topics=None):
    if not isinstance(brief, str) or not brief.strip():
        raise ValueError('Describe the intended object or observed defect')
    if topics is None:
        topics = []
    if not isinstance(topics, list) or not all(isinstance(t, str) and t in EXTRA for t in topics):
        raise ValueError('Unknown quality topic')

    def matches(pattern):
        return re.search(r'\b(?:' + pattern + r')\b', brief, re.I) is not None

    selected = set(topics) | {t for t, pattern in HINTS.items() if matches(pattern)}
    if 'stand' in selected:
        selected.add('load')
    if 'flex' in selected:
        selected.add('fit')
    checks = BASE | {k: v for k, v in EXTRA.items() if k in selected}
    symptoms = {k: dict(inspect=observe, trial=trial, source=source)
                for k, (pattern, source, observe, trial) in DEFECTS.items() if matches(pattern)}
    if matches(r'clips?|snap(?:s|fit|ping)?|latch(?:es)?|teeth|tooth') and 'flex' in selected:
        # Keep job-specific prompts out of the shared rule dictionaries.
        checks['flex'] = dict(checks['flex'], reference=(
            'Before CAD for a replacement, measure one original tooth at the root and hook. '
            'Record width and thickness separately at each section, including where across a curved wall. '
            'Keep axial engagement separate. Compare the same sections in the export. '
            'A mating opening or previous revision cannot supply missing measurements. '
            'Hold reproduction claims while any section is unknown.'))
        if 'fracture' in symptoms:
            symptoms['fracture'].update(
                inspect='Record the failed revision. Compare original, exported and printed root and hook '
                        'sections separately. Locate the break relative to layer planes and inspect local paths.',
                trial='Hold repeat prints. Resolve section differences, check slot clearance through deflection '
                      'and review bending direction before a revised full-scale coupon. Keep strength unverified.')
    refs = {s for item in checks.values() for s in item['sources']}
    refs.update(item['source'] for item in symptoms.values())
    return dict(status='advisory', instructions='Confirm relevance against the brief. Ask only for '
                'missing facts that change the outcome. Treat diagnostics as hypotheses. '
                'No CAD, slice or physical results have been verified.',
                ams2_pro=drying.hints(brief), mechanics=mechanics.hints(selected), checks=checks, diagnostics=symptoms, sources={s: SOURCES[s] for s in sorted(refs)})


def compare(required, priorities, candidates):
    """Filter reviewer observations, then minimize declared penalties in priority order."""
    for names in (required, priorities):
        if (not isinstance(names, list) or not names or
                not all(isinstance(n, str) and n.strip() for n in names) or len(set(names)) != len(names)):
            raise ValueError('Use nonempty unique names for requirements and priorities')
    if set(required) & set(priorities) or not isinstance(candidates, list) or len(candidates) < 2:
        raise ValueError('Separate requirements from preferences and compare at least two alternatives')
    excluded, scores, seen = {}, {}, set()
    for item in candidates:
        if not isinstance(item, dict) or set(item) - {'name', 'checks', 'metrics'}:
            raise ValueError('Invalid candidate')
        name = item.get('name')
        if not isinstance(name, str) or not name.strip() or name in seen:
            raise ValueError('Each candidate needs a unique name')
        seen.add(name)
        issues, values = [], []
        for field, names in [('checks', required), ('metrics', priorities)]:
            observations = item.get(field, {})
            if not isinstance(observations, dict) or set(observations) - set(names):
                raise ValueError('Undeclared ' + field)
            for key in names:
                entry = observations.get(key, {})
                if not isinstance(entry, dict):
                    raise ValueError('Expected value and evidence for ' + key)
                value, evidence = entry.get('value'), entry.get('evidence')
                if field == 'checks' and value != 'pass':
                    issues.append(key + (' failed' if value == 'fail' else ' pending'))
                elif not isinstance(evidence, str) or not evidence.strip():
                    issues.append(key + ' lacks evidence')
                elif field == 'metrics':
                    if type(value) not in (int, float) or not 0 <= value < math.inf:
                        raise ValueError('Use finite nonnegative penalties for ' + key)
                    values.append(value)
        if issues:
            excluded[name] = issues
        else:
            scores[name] = values
    order = sorted(scores, key=scores.get)
    best = [name for name in order if scores[name] == scores[order[0]]]
    decisive = {}
    for name in order[len(best):]:
        decisive[name] = next(k for k, a, b in zip(priorities, scores[best[0]], scores[name]) if a < b)
    return dict(status='advisory', required=required, priorities=priorities, preferred=best,
                penalties={name: scores[name] for name in order}, first_disadvantage=decisive,
                excluded=excluded, limitation='Reviewer inputs only. Evidence references are not '
                'verified. No review status or print permission changes.')


def pocket_review(advice, observation, deficits):
    """Attach the organizer's measured evidence to the relevant planning checks."""
    findings = dict(zip(('left', 'center', 'right'), deficits, strict=True))
    return dict(status='revise' if any(deficits) else 'nominal_openings_met',
                sha256=observation['mesh']['sha256'],
                pockets=dict(rule=advice['checks']['pockets'], shortfall_mm=findings,
                             measured_mm=observation['openings_mm'], walls_mm=observation['walls_mm']),
                bed=dict(rule=advice['checks']['bed'], expected_base_mm2=observation['base_mm2'],
                         first_layer='pending'),
                pending=['Rim finish and hand access', 'Support and seam positions',
                         'Process, slice and physical trial'])


def section_review(components, holes, rows):
    """Compare every offset to the original mesh, even without a zero-offset row."""
    variants = []
    for row in rows:
        dc, dh = row['components']-components, row['holes']-holes
        variants.append(dict(offset_mm=row['offset_mm'], line_mm=row['line_mm'],
                             component_change=dc, hole_change=dh,
                             uncovered_fraction=row['uncovered_mm2']/row['area_mm2'],
                             action=('Review changed topology before considering coverage.'
                                     if dc or dh else 'Inspect individual gaps and strokes in actual paths.')))
    return dict(status='geometric_estimate', original=dict(components=components, holes=holes),
                variants=variants, guidance=EXTRA['detail'],
                limitation='Equal counts can mask local changes. No slice or physical outcome inferred.')


def screen_review(report):
    """Turn geometric findings into bounded actions. Keep process and design limits separate."""
    notes = []
    poses = report['orientations']['shortlist']
    if poses:
        notes.append('Compare '+', '.join(poses)+' up in the slicer. '+BASE['orientation']['verify'])
    else:
        notes.append('No stable planar base found among the tested poses. Try another face or a custom axis.')
    wall = report['thickness']
    if wall.get('design',{}).get('below_samples'):
        notes.append('Below the design minimum at sampled locations. Cross-check the section and '
                     'consider local thickening while protecting clearances.')
    if wall.get('line',{}).get('below_samples'):
        notes.append('Some upright surfaces in +Z are thinner than the stated extrusion width. '
                     'Check actual path continuity before changing the design.')
    if wall['unknown']:
        notes.append('Some inward rays have ambiguous exits. Cross-check these locations in CAD.')
    if report['root_edges'] or any(p['neck'] for p in report['profiles'].values()):
        notes.append('Review flagged inside corners and reduced sections against the actual load path. '
                     + EXTRA['load']['choice'])
    return notes


def corrections(report):
    """Propose bounded changes from measured findings, with a way to reject each."""
    proposals = []
    poses = report['orientations']
    initial = poses['candidates'][0]
    for plane in report.get('ledges', []):
        width = plane['ring_width_mm']
        trial = (f'Possible ring, radial width {width:.2f} mm. If external, trial a taper rising '
                 f'at least {width:.2f} mm into the barrel. ' if width else
                 'For a free flange underside trial a taper or chamfer with rise at least equal to run. ')
        proposals.append(dict(action='review_ledge', **plane,
            check=f"+Z height {plane['z_mm']:.4f} mm, {plane['area_mm2']:.3f} mm² horizontal underside. "
                  'Locate each ledge and check bridge anchors. ' + trial +
                  'Protect seating faces, bore and clearance. Compare orientations if constrained.'))
    if 'comparison' in report:
        proposals.append(dict(action='verify_revision', check=report['comparison']['scope']))
    if report['thickness'].get('line',{}).get('below_samples'):
        proposals.append(dict(action='verify_width', check='Inspect narrow walls for continuous sliced paths.'))
    if report['thickness']['unknown']:
        proposals.append(dict(action='verify_thickness', check='Cross-check ambiguous wall samples in CAD.'))
    if initial['warnings']:
        proposals.append(dict(action='verify_base', check='Check bed stability and contact in the selected pose.'))
    for label in poses['shortlist']:
        if label == '+Z' or '+Z' in poses['shortlist']:
            continue
        row = next(r for r in poses['candidates'] if r['up'] == label)
        proposals.append(dict(action='reorient', up=label,
                              projected_reduction_mm2=initial['projected_down_mm2']-row['projected_down_mm2'],
                              check='Preserve geometry. Compare contact, downward faces and adjacent sections.'))
    wall = report['thickness']
    if wall.get('design', {}).get('below_samples'):
        proposals.append(dict(action='thicken', at_mm=wall['point_mm'],
                              sampled_deficit_mm=wall['design']['limit_mm']-wall['minimum_mm'],
                              check='Section the local wall. Grow only into confirmed free space and recheck all fits.'))
    if report['longest_root']:
        edge = report['longest_root']
        proposals.append(dict(action='blend', edge=edge,
                              check='Compare a radius and a straight brace. Protect seating faces and tool access.'))
    for axis, profile in report['profiles'].items():
        if profile['neck']:
            proposals.append(dict(action='inspect_section', axis=axis, **profile['neck'],
                                  check='Identify the load path before adding ribs. Preserve intentional openings.'))
    if initial['review_area_mm2'] > 0:
        proposals.append(dict(action='review_underside',
                              check='Inspect anchors. Compare a local bevel or a split with the best stable pose.'))
    return proposals


def layer_review(report, features, requirements):
    """Probe reviewer-declared bed-coordinate regions against selected command lines."""
    from shapely import LineString, Point, box
    advice = plan(features.get('symptom') or requirements.get('idea') or 'print review')
    by_layer = {r['layer']:r for r in report['layers']}
    observations = []
    for item in features.get('regions',[]):
        x,y,u,v = item['bounds_mm']
        if not (all(math.isfinite(n) for n in (x,y,u,v)) and x<u and y<v):
            raise ValueError('Use positive-area feature rectangles')
        region = box(x,y,u,v)
        kind = item['kind']
        if kind not in ('show','touch','opening','detail','roof','colour','pocket'):
            raise ValueError('Unknown feature kind')
        row = by_layer.get(item['layer'])
        entry = dict(name=item['name'],kind=kind,layer=item['layer'],status='unobserved')
        observations.append(entry)
        if not row:
            report['pending'].append('Missing layer for '+item['name'])
            continue
        hits = [p for p in row['paths'] if p['group']!='auxiliary' and
                LineString([p['a'],p['b']]).distance(region)<p['width_mm']/2]
        model = [p for p in hits if p['group']!='support']
        support = [p['line'] for p in hits if p['group']=='support']
        seams = [p['line'] for p in model if p['start'] and p['role']=='Outer wall'
                 and region.covers(Point(p['a']))]
        tools = sorted({p['tool'] for p in model if p['tool'] is not None})
        issues = []
        if kind in ('show','touch'):
            if seams:
                issues.append('Check visible start. Trial a rear seam and recheck adjacent faces.')
            if support:
                issues.append('Contact risk. Compare orientation or split and verify access.')
        if kind in ('opening','pocket') and (support or model):
            issues.append('Inspect intrusion and removal access. Preserve opening on revision.')
        if kind in ('detail','colour','roof') and not model:
            issues.append('Missing path. Check matched mesh section and wall generator.')
        if kind=='roof' and not any(p['group']=='roof' for p in model):
            issues.append('No top surface annotation')
        if kind=='colour' and (tools!=[item['tool']] or any(p['tool'] is None for p in model)):
            issues.append('Tool unknown or unexpected. Confirm actual filament mapping.')
        if 'stroke_mm' in item and model and min(p['width_mm'] for p in model)>item['stroke_mm']:
            issues.append('Annotated lines wider than intended stroke. Check enclosed spaces.')
        entry.update(status='review' if issues else 'observed',issues=issues,tools=tools,
                     support_lines=support,start_lines=seams,model_lines=[p['line'] for p in model])
        report['pending'].extend(item['name']+' — '+issue for issue in issues)
    return dict(observations=observations,hypotheses=advice['diagnostics'],sources=advice['sources'],
                source_review='2026-12-12',checks=advice['checks'],
                limits='Region overlap is a review cue. Test finish, grip, support removal and legibility physically.')


def guidance(claims,profile,as_of):
    """Keep local, versioned process advice conditional on the actual job."""
    from datetime import date
    today = date.fromisoformat(as_of)
    accepted,excluded = {},[]
    for row in claims:
        if not all(row.get(k) for k in ('decision','source','edition','reviewed','expires','conditions')):
            excluded.append(dict(claim=row,reason='missing provenance or scope'))
            continue
        if not date.fromisoformat(row['reviewed']) <= today <= date.fromisoformat(row['expires']):
            excluded.append(dict(claim=row,reason='outside review period'))
        elif any(v is None or profile.get(k)!=v for k,v in row['conditions'].items()):
            excluded.append(dict(claim=row,reason='conditions differ'))
        else:
            accepted.setdefault(row['decision'],[]).append(row)
    conflicts = {}
    for key,rows in list(accepted.items()):
        if any((row['value'],row.get('unit'))!=(rows[0]['value'],rows[0].get('unit')) for row in rows):
            conflicts[key] = accepted.pop(key)
    return dict(as_of=as_of,applicable=accepted,excluded=excluded,conflicts=conflicts)
