"""Check sheet metal measurements against a supplier profile. Reads files only. Never uploads, quotes or orders."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from .paths import ROOT, write

SUPPLIERS = Path(__file__).resolve().parent/'suppliers'
STATUSES = ('official', 'blog', 'derived')
TESTS = ('one_of', 'at_least', 'at_most', 'matches', 'metric')
JOB = '[a-zA-Z0-9][a-zA-Z0-9_-]*'
EPS = .002          # Covers CAD rounding and the sampling of arcs, in mm.
RANK = dict(**{'pass': 0}, unknown=1, fail=2)
NOT_CHECKED = ['strength and stiffness', 'notches and other open cuts beside a bend', 'tool access when bending a closed shape',
               'differences between the STEP file and the flat pattern that keep the same volume']


class Missing(Exception):
    """A rule cannot be judged from the supplied data. Its result is unknown, never pass."""


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Supplier profiles

def verify_profile(data):
    """Every limit must say where it comes from, when it was read and how far it can be trusted."""
    if not isinstance(data, dict) or data.get('schema') != 1 or data.get('process') != 'sheet_metal':
        raise ValueError('Unsupported supplier profile')
    limits = data.get('limits')
    if not isinstance(limits, list) or not limits or not isinstance(data.get('drawing'), dict):
        raise ValueError('A supplier profile needs limits and its drawing rule')
    ids = [r.get('id') if isinstance(r, dict) else None for r in limits]
    if len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise ValueError('Each supplier limit needs its own id')
    for row in [*limits, data['drawing'], *data.get('tolerances', []), *data.get('order', []), *data.get('forming', []),
                *(r['other_tooling'] for r in limits if 'other_tooling' in r)]:
        if (row.get('status') not in STATUSES or not str(row.get('source', '')).startswith('https://')
                or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(row.get('read', '')))):
            raise ValueError(f"{row.get('id', 'entry')} needs a source URL, the date read and a status")
    for row in limits:
        table, test = row.get('by_thickness'), row.get('test')
        bounded = (number(row.get('value')) or number(row.get('thickness_factor')) or
                   (isinstance(table, dict) and table and all(number(float(k)) and number(v) for k, v in table.items())))
        if (test not in TESTS or row.get('measure') not in MEASURES
                or (test == 'one_of' and not (isinstance(row.get('values'), list) and row['values']))
                or (test in ('at_least', 'at_most', 'matches') and not bounded)
                or (test == 'matches' and not number(row.get('within')))
                or ('other_tooling' in row and not all(number(row['other_tooling'].get(k)) for k in ('at_least', 'at_most')))):
            raise ValueError(f"{row['id']} is not a usable limit")
    return data


def profile(name):
    path = SUPPLIERS/f'{name}.json'
    if not isinstance(name, str) or not re.fullmatch('[a-z0-9][a-z0-9_-]*', name) or not path.is_file():
        raise ValueError('Unknown supplier. Available: '+', '.join(sorted(p.stem for p in SUPPLIERS.glob('*.json'))))
    return verify_profile(json.loads(path.read_text()))


# SolidCraft output

def kind_of(item):
    if not isinstance(item, dict):
        return None
    if 'flat_size_mm' in item and isinstance(item.get('bends'), list):
        return 'flat'
    if item.get('format') == 'json' and isinstance(item.get('text'), str):
        return 'table'
    if isinstance(item.get('holes'), list) and isinstance(item.get('groups'), list):
        return 'holes'
    if 'thickness_mm' in item and isinstance(item.get('bend_radii_mm'), list):
        return 'body'
    # A reopened STEP file has bodies and imported features only. A design that still has its own timeline is not the export.
    if isinstance(item.get('bodies'), list) and isinstance(item.get('timeline'), list) and item['timeline'] and all(
            isinstance(f, dict) and f.get('type') == 'BaseFeature' for f in item['timeline']):
        return 'step'
    return None


def read(documents):
    """Recognise command replies by shape, in single files or in the results list of a headless build."""
    found, bodies = {}, set()
    for document in documents:
        here = {}
        for item in document if isinstance(document, list) else [document]:
            kind = kind_of(item)
            if kind:
                here[kind] = json.loads(item['text']) if kind == 'table' else item
                if kind in ('flat', 'table'):
                    bodies.add(here[kind].get('body'))
                if len(bodies) > 1:
                    raise ValueError('The measurements describe several sheet bodies. Check one body at a time')
        if set(here) & set(found):
            raise ValueError('The same measurement appears in more than one file. Supply one current set')
        found.update(here)
    if not found:
        raise ValueError('No sheet metal measurements found in these files')
    flat, table, body = (found.get(k) for k in ('flat', 'table', 'body'))
    if table is not None and kind_of(table) != 'flat':
        raise ValueError('The bend table has no flat pattern data')
    if flat and table and (flat.get('body') != table.get('body') or flat.get('thickness') != table.get('thickness')
                           or flat['bends'] != table['bends']):
        raise ValueError('The flat pattern and the bend table disagree. Measure one revision again')
    flat = flat or table
    if flat and not (number(flat.get('thickness')) and flat['thickness'] > 0):
        raise ValueError('The flat pattern has no thickness')
    if flat and body and abs(flat['thickness']-body['thickness_mm']) > EPS:
        raise ValueError('The body and the flat pattern have different thicknesses. Measure one revision again')
    return dict(flat=flat, holes=found.get('holes'), body=body, step=found.get('step'))


# Plane geometry. Circles stay exact and other curves become short lines.

def arc_points(arc):
    (x, y), r = arc['center'], arc['radius']
    step = 2*math.acos(max(0., 1-.0005/r)) if r > .0005 else math.pi/2
    n = max(2, math.ceil(math.radians(abs(arc['sweep_deg']))/step))
    return [(x+r*math.cos(a), y+r*math.sin(a)) for a in
            (math.radians(arc['start_deg']+arc['sweep_deg']*i/n) for i in range(n+1))]


def shape(item):
    """A circle as (centre, radius) or a closed loop of points."""
    if 'circle' in item:
        return tuple(item['circle']['center']), item['circle']['radius']
    arcs = [s['arc'] for s in item['segments'] if 'arc' in s]
    if arcs and len(arcs) == len(item['segments']) and abs(sum(a['sweep_deg'] for a in arcs)) > 359.99 and all(
            math.dist(a['center'], arcs[0]['center']) < 1e-6 and abs(a['radius']-arcs[0]['radius']) < 1e-6 for a in arcs):
        return tuple(arcs[0]['center']), arcs[0]['radius']
    points = []
    for s in item['segments']:
        points += s.get('line') or s.get('polyline') or arc_points(s['arc'])
    return loop(points)


def loop(points):
    clean = []
    for p in points:
        if not clean or math.dist(p, clean[-1]) > 1e-7:
            clean.append(tuple(p))
    if len(clean) > 1 and math.dist(clean[0], clean[-1]) <= 1e-7:
        clean.pop()
    if len(clean) < 3:
        raise ValueError('A cut-out or outline is not a closed shape')
    return clean


def area(s):
    return math.pi*s[1]**2 if is_circle(s) else abs(sum(cross(a, b) for a, b in sides(s)))/2


def perimeter(s):
    return 2*math.pi*s[1] if is_circle(s) else sum(math.dist(a, b) for a, b in sides(s))


def is_circle(s):
    return isinstance(s, tuple)


def sides(points):
    return list(zip(points, points[1:]+points[:1]))


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def minus(a, b):
    return a[0]-b[0], a[1]-b[1]


def to_segment(p, a, b):
    d, q = minus(b, a), minus(p, a)
    length = d[0]**2+d[1]**2
    t = max(0., min(1., (q[0]*d[0]+q[1]*d[1])/length)) if length else 0.
    return math.dist(p, (a[0]+t*d[0], a[1]+t*d[1]))


def crossing(a, b, c, d):
    def turn(p, q, r):
        return cross(minus(q, p), minus(r, p))
    return turn(a, b, c)*turn(a, b, d) < 0 and turn(c, d, a)*turn(c, d, b) < 0


def inside(p, points):
    hit = False
    for (x1, y1), (x2, y2) in sides(points):
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2-x1)*(p[1]-y1)/(y2-y1)+x1:
            hit = not hit
    return hit


def gap(a, b, filled=True):
    """Distance between two shapes. Filled shapes that touch or contain each other are 0 apart."""
    if is_circle(a) and is_circle(b):
        return max(0., math.dist(a[0], b[0])-a[1]-b[1])
    if is_circle(b):
        a, b = b, a
    if is_circle(a):
        if filled and inside(a[0], b):
            return 0.
        return max(0., min(to_segment(a[0], *s) for s in sides(b))-a[1])
    if filled and (inside(a[0], b) or inside(b[0], a)):
        return 0.
    best = math.inf
    for p, q in sides(a):
        for r, s in sides(b):
            if crossing(p, q, r, s):
                return 0.
            best = min(best, to_segment(p, r, s), to_segment(q, r, s), to_segment(r, p, q), to_segment(s, p, q))
    return best


def width(s):
    """Narrowest width of a round or convex cut-out."""
    if is_circle(s):
        return 2*s[1]
    turns = [cross(minus(q, p), minus(r, q)) for (p, q), (_, r) in zip(sides(s), sides(s)[1:]+sides(s)[:1])]
    if min(turns) < -1e-9 and max(turns) > 1e-9:
        raise Missing('the narrowest width of an irregular cut-out is not measured')
    return min(max(abs(cross(minus(q, p), minus(r, p)))/math.dist(p, q) for r in s) for p, q in sides(s))


class Bend:
    def __init__(self, row, thickness):
        self.number, self.radius, self.direction = row['bend'], row['radius'], row['direction']
        a, b = tuple(row['start']), tuple(row['end'])
        self.length, self.half = math.dist(a, b), row['allowance']/2
        if not all(map(number, (self.radius, self.half, row['angle_deg']))) or self.length <= 0 or self.half <= 0:
            raise ValueError('A bend has no usable size')
        self.start, self.along = a, ((b[0]-a[0])/self.length, (b[1]-a[1])/self.length)
        self.across = -self.along[1], self.along[0]
        # From the tangent, where the bend starts, to the sharp outer corner. Past 90 degrees to the outermost face.
        angle = math.radians(row['angle_deg'])
        # A folded bend keeps the length of its middle layer, whatever K-factor the flat pattern uses.
        self.extra = (angle*(self.radius+thickness/2)-row['allowance'])*self.length*thickness
        self.setback = (self.radius+thickness)*(math.tan(angle/2) if angle < math.pi/2 else 1.)

    def at(self, along, across):
        return tuple(self.start[i]+along*self.along[i]+across*self.across[i] for i in (0, 1))

    @property
    def zone(self):
        return [self.at(0, -self.half), self.at(self.length, -self.half), self.at(self.length, self.half), self.at(0, self.half)]


def hits(origin, direction, points):
    """Distances along a ray to the sides of a loop."""
    found = []
    for a, b in sides(points):
        d = minus(b, a)
        scale = cross(direction, d)
        if abs(scale) > 1e-12:
            t, u = cross(minus(a, origin), d)/scale, cross(minus(a, origin), direction)/scale
            if t > -1e-6 and -1e-9 <= u <= 1+1e-9:
                found.append(max(0., t))
    return found


class Part:
    """Measured values for the rules. Each item is a label with the strict and the generous reading of one size."""

    def __init__(self, data, material=None):
        self.data, self.named_material = data, material
        flat = data['flat']
        self.flat, self.thickness = flat, None
        if flat:
            self.thickness = flat['thickness']
            self.bends = [Bend(row, self.thickness) for row in flat['bends']]
            self.cutouts = [shape(s) for s in flat['cutout_shapes']]
            self.outlines = ([shape(s) for s in flat['outline_shapes']] if flat.get('outline_shapes')
                             else [loop(p) for p in flat.get('outline') or []])
        elif data['body']:
            self.thickness = data['body']['thickness_mm']

    def need(self, *kinds):
        names = dict(flat='sheet.flat_pattern', holes='inspect.holes', body='sheet.measure_body',
                     step='the exported STEP file, measured with solidcraft-cli eval')
        absent = [names[k] for k in kinds if not self.data[k]]
        if absent:
            raise Missing('needs '+' and '.join(absent))

    def own_holes(self):
        self.need('holes')
        holes, name = self.data['holes'], self.flat and self.flat.get('body')
        if holes.get('outside_within') or any(name in (None, u.get('body')) for u in holes.get('unchecked') or []):
            raise Missing('inspect.holes did not cover the whole part')
        return [h for h in holes['holes'] if name in (None, h.get('body'))]

    def material(self):
        if not isinstance(self.named_material, str) or not self.named_material.strip():
            raise Missing('no material chosen')
        return [('', self.named_material, self.named_material)]

    def sheet_thickness(self):
        if self.thickness is None:
            raise Missing('needs sheet.flat_pattern or sheet.measure_body')
        return [('', self.thickness, self.thickness)]

    def thickness_count(self):
        # SolidCraft refuses to measure a body without one even thickness, so a reply means there is one.
        self.need('body')
        return [('', 1, 1)]

    def blank_length(self):
        self.need('flat')
        size = max(self.flat['blank_size_mm'])
        return [('', size, size)]

    def outside_bend_radius(self):
        self.need('flat')
        if self.flat.get('rolls'):
            raise Missing('rolled panels are not covered')
        for r in self.data['body']['bend_radii_mm'] if self.data['body'] else []:
            if not any(abs(r-b.radius) <= EPS for b in self.bends):
                raise Missing('the body and the flat pattern give different bend radii')
        return [(f'bend {b.number}', b.radius+self.thickness, b.radius+self.thickness) for b in self.bends]

    def panels(self):
        """Flat material on both sides of each bend, out to the edge or to the next parallel bend."""
        self.need('flat')
        if not self.outlines or any(is_circle(o) for o in self.outlines):
            raise Missing('the flat pattern has no usable outline')
        legs, between = [], {}
        for i, bend in enumerate(self.bends):
            for side in (-1, 1):
                ray = tuple(side*v for v in bend.across)
                spots = [bend.length*(k+.5)/40 for k in range(40)]+[bend.length*.001, bend.length*.999]
                for p in (p for o in self.outlines for p in o):
                    d = minus(p, bend.start)
                    along = d[0]*bend.along[0]+d[1]*bend.along[1]
                    spots += [s for s in (along-.001, along+.001) if 0 < s < bend.length]
                reach, near = [], {}
                for spot in spots:
                    origin = bend.at(spot, side*bend.half)
                    edge = min((h for o in self.outlines for h in hits(origin, ray, o)), default=None)
                    if edge is None:
                        raise Missing(f'the outline does not enclose bend {bend.number}')
                    stop = None
                    for j, other in enumerate(self.bends):
                        if j != i and abs(cross(bend.along, other.along)) < 1e-6:
                            found = hits(origin, ray, other.zone)
                            if found and min(found) < edge and (stop is None or min(found) < stop[0]):
                                stop = min(found), j
                    if stop:
                        near[stop[1]] = min(stop[0], near.get(stop[1], math.inf))
                    else:
                        reach.append(edge)
                for j, distance in near.items():
                    between[min(i, j), max(i, j)] = distance
                if reach:
                    legs.append((f'bend {bend.number}', min(reach), max(reach)+bend.setback))
        return legs, between

    def flange(self):
        return self.panels()[0]

    def pairs(self, same):
        items = []
        for (i, j), flat in self.panels()[1].items():
            a, b = self.bends[i], self.bends[j]
            if (a.direction == b.direction) == same:
                items.append((f'bends {a.number} and {b.number}', flat, flat+a.setback+b.setback))
        return items

    def u_width(self):
        return self.pairs(True)

    def offset_width(self):
        return self.pairs(False)

    def perforations(self, value):
        return [('perforation', value(p), value(p)) for p in self.flat.get('perforations') or []]

    def hole_diameter(self):
        self.need('flat')
        holes = self.own_holes()
        round_holes = [c for c in self.cutouts if is_circle(c)]
        if not self.flat.get('perforations') and sum(bool(h.get('through')) for h in holes) != len(round_holes):
            raise Missing('inspect.holes and the flat pattern list a different number of round holes')
        sizes = [(f'hole {i}', h['diameter']) for i, h in enumerate(holes, 1)]
        sizes += [(f'cut-out {i}', width(c)) for i, c in enumerate(self.cutouts, 1) if not is_circle(c)]
        return [(label, v, v) for label, v in sizes]+self.perforations(lambda p: p['diameter'])

    def hole_spacing(self):
        self.need('flat')
        items = []
        for i, a in enumerate(self.cutouts):
            for j, b in enumerate(self.cutouts[:i]):
                v = gap(a, b)
                items.append((f'cut-outs {j+1} and {i+1}', v, v))
        return items+self.perforations(lambda p: p['pitch']-p['diameter'])

    def hole_to_edge(self):
        self.need('flat')
        if not self.outlines:
            raise Missing('the flat pattern has no outline')
        items = []
        for i, c in enumerate(self.cutouts, 1):
            v = min(gap(c, o, filled=False) for o in self.outlines)
            items.append((f'cut-out {i}', v, v))
        return items+self.perforations(lambda p: p['margin'])

    def to_bend(self, round_hole):
        self.need('flat')
        items = []
        for i, c in enumerate(self.cutouts, 1):
            if is_circle(c) == round_hole:
                for b in self.bends:
                    v = gap(c, b.zone)
                    # A hole that reaches into the bend has no distance under either reading.
                    items.append((f'cut-out {i} to bend {b.number}', v, v+b.setback if v > 0 else 0.))
        if round_hole and self.bends:
            items += self.perforations(lambda p: p['margin'])
        return items

    def volumes(self):
        """Volume of the exported part, of the flat pattern cut and folded, and how far they may differ."""
        self.need('flat', 'step')
        if not self.outlines or self.flat.get('perforations'):
            raise Missing('the flat pattern has no volume to compare with the STEP file')
        solids = self.data['step']['bodies']
        own = [b for b in solids if b.get('name') == self.flat.get('body')] if len(solids) > 1 else solids
        if len(own) != 1 or not own[0].get('closed') or not number(own[0].get('volume_mm3')):
            raise Missing('the STEP file has no single closed body for this sheet')
        folded = (sum(map(area, self.outlines))-sum(map(area, self.cutouts)))*self.thickness+sum(b.extra for b in self.bends)
        # An edge may be off by EPS. A cut-out through a bend also removes part of that bend's difference.
        slack = EPS*self.thickness*sum(map(perimeter, self.outlines+self.cutouts))
        slack += sum(abs(b.extra) for b in self.bends if any(gap(c, b.zone) == 0 for c in self.cutouts))
        return own[0]['volume_mm3'], folded, slack

    def threads(self):
        return [(f'hole {i}', h['thread']['designation'], None) for i, h in enumerate(self.own_holes(), 1) if h.get('thread')]


MEASURES = dict(material=Part.material, thickness=Part.sheet_thickness, thickness_count=Part.thickness_count,
                blank_length=Part.blank_length, outside_bend_radius=Part.outside_bend_radius, flange=Part.flange,
                u_width=Part.u_width, offset_width=Part.offset_width, hole_diameter=Part.hole_diameter,
                hole_spacing=Part.hole_spacing, hole_to_edge=Part.hole_to_edge,
                round_hole_to_bend=lambda p: p.to_bend(True), other_hole_to_bend=lambda p: p.to_bend(False),
                threads=Part.threads)


# Rules

def bound(rule, thickness):
    if rule['test'] in ('one_of', 'metric'):
        return rule.get('values')
    if 'by_thickness' in rule:
        if thickness is None:
            raise Missing('thickness unknown')
        row = next((v for k, v in rule['by_thickness'].items() if abs(float(k)-thickness) <= EPS), None)
        if row is None:
            raise Missing(f'the supplier lists no value for {thickness:g} mm')
        return row
    parts = [rule['value']] if 'value' in rule else []
    if 'thickness_factor' in rule:
        if thickness is None:
            raise Missing('thickness unknown')
        parts.append(rule['thickness_factor']*thickness)
    return (min if rule['test'] == 'at_most' else max)(parts)


def judge(rule, limit, low, high):
    test = rule['test']
    if test == 'metric':
        return 'pass' if re.match(r'M\d', low.strip()) else 'fail'
    if test == 'one_of':
        if isinstance(low, str):
            return 'pass' if low.strip().casefold() in (v.casefold() for v in limit if isinstance(v, str)) else 'fail'
        return 'pass' if any(abs(low-v) <= EPS for v in limit) else 'fail'
    if test == 'matches':
        return 'pass' if abs(low-limit) <= rule['within']+1e-6 else 'fail'
    if test == 'at_most':
        return 'pass' if high <= limit+EPS else 'fail' if low > limit+EPS else 'unknown'
    return 'pass' if low >= limit-EPS else 'fail' if high < limit-EPS else 'unknown'


def shown(value):
    return round(value, 3) if number(value) else value


def evaluate(rules, data, material=None):
    """One result per limit: pass, fail or unknown. Nothing missing ever passes."""
    try:
        part = Part(data, material)
        results = [apply(rule, part) for rule in rules['limits']]
        results += extras(rules, part)
    except (KeyError, TypeError, AttributeError, IndexError, ZeroDivisionError) as exc:
        raise ValueError('Unexpected SolidCraft output. Measure the part again') from exc
    counts = {k: sum(r['result'] == k for r in results) for k in RANK}
    notes = []
    if part.flat and part.bends:
        notes.append(f"The flat size follows the K-factor in the model, {part.flat['k_factor']:g}. "
                     + ('The supplier does not publish one. Order from the STEP file and treat the flat pattern as reference.'
                        if any('K-factor' in u for u in rules.get('unpublished', [])) else 'Compare it with the supplier\'s value.'))
    return dict(method='sheet-v1', supplier=rules['id'], material=material, thickness_mm=shown(part.thickness),
                complete=not counts['fail'] and not counts['unknown'], counts=counts, results=results,
                not_checked=NOT_CHECKED, notes=notes, authorization=False)


def apply(rule, part):
    row = dict(id=rule['id'], title=rule['title'], result='unknown', status=rule['status'], source=rule['source'], read=rule['read'])
    try:
        items = MEASURES[rule['measure']](part)
        if not items:
            return row | dict(result='pass', detail='none in this part')
        limit = bound(rule, part.thickness)
    except Missing as exc:
        return row | dict(detail=str(exc))
    judged = [(judge(rule, limit, low, high), label, low, high) for label, low, high in items]
    worst = max((r for r, *_ in judged), key=RANK.get)
    row.update(result=worst, limit=limit, test=rule['test'])
    if rule['test'] in ('at_least', 'at_most'):
        pick = min if rule['test'] == 'at_least' else max
        _, label, low, high = pick((j for j in judged if j[0] == worst), key=lambda j: j[2])
        row['measured'] = shown(low) if high is None or abs(high-low) <= EPS else [shown(low), shown(high)]
        row['where'] = label
        if worst == 'unknown':
            row['detail'] = 'the result depends on where the supplier measures from'
    else:
        row['measured'] = sorted({shown(low) for r, _, low, _ in judged if r == worst})
        row['where'] = ', '.join(label for r, label, *_ in judged if r == worst and label)
    if rule['measure'] == 'outside_bend_radius' and worst == 'fail':
        target = limit-part.thickness
        row['detail'] = (f'Model an inside radius of {target:g} mm, derived as outside {limit:g} less thickness {part.thickness:g}')
        tools = rule.get('other_tooling')
        # The supplier may not say whether its tool radius is inside or outside, so either reading keeps the question open.
        if tools and all(any(tools['at_least']-EPS <= r <= tools['at_most']+EPS for r in (low, low-part.thickness))
                         for result, _, low, _ in judged if result == 'fail'):
            row.update(result='unknown', detail=f"{tools['note']} Ask the supplier, or: {row['detail']}")
    if 'note' in rule and worst != 'pass':
        row['note'] = rule['note']
    return row


def extras(rules, part):
    """Features that the limits do not describe. They stay unknown instead of passing unnoticed."""
    drawing = rules['drawing']
    row = dict(id='drawing', title='2D drawing where the supplier needs one', result='unknown',
               **{k: drawing[k] for k in ('status', 'source', 'read')})
    other = dict(id='other_features', title='Features without a published limit', result='unknown', status='derived',
                 source=drawing['source'], read=drawing['read'])
    shape_row = dict(id='finished_shape', title='Exported part is the flat pattern, cut and bent', result='unknown', status='derived',
                     source=drawing['source'], read=drawing['read'])
    try:
        part.need('flat')
        holes = part.own_holes()
    except Missing as exc:
        return [row | dict(detail=str(exc)), other | dict(detail=str(exc)), shape_row | dict(detail=str(exc))]
    found = [name for name, here in (('threads', any(h.get('thread') for h in holes)), ('hardware', part.flat.get('hardware')))
             if here and name in drawing['needed_for']]
    row.update(dict(detail='needed for '+' and '.join(found), note=drawing['note']) if found
               else dict(result='pass', detail='no threads or press-in hardware in the model'))
    forming = ' '.join(f['text'] for f in rules.get('forming', []))
    try:
        real, folded, slack = part.volumes()
        if abs(real-folded) <= slack:
            shape_row.update(result='pass', detail='the volumes agree')
        else:
            shape_row['detail'] = (f'the STEP file holds {real:.1f} mm3 and the flat pattern gives {folded:.1f} mm3. The part has a shape '
                                   'these limits do not cover, such as a stamp, or the files are from different revisions')
            shape_row['needs_answer'] = True
            if forming:
                shape_row['note'] = forming
    except Missing as exc:
        shape_row['detail'] = str(exc)
    names = dict(pockets='pockets', beads='formed beads', rolls='rolled panels', bores='holes drilled into the rim')
    odd = [label for key, label in names.items() if part.flat.get(key)]
    odd += [label for label, here in (('blind holes', any(not h.get('through') for h in holes)),
                                      ('countersinks or counterbores', any(h.get('countersink') or h.get('counterbore') for h in holes)),
                                      ('holes at an angle', any(h.get('off_normal') for h in holes))) if here]
    other.update(dict(detail=', '.join(odd)) if odd else dict(result='pass', detail='none in this part'))
    if part.flat.get('beads'):
        other['needs_answer'] = True
        if forming:
            other['note'] = forming
    return [row, other, shape_row]


def load(paths):
    return read([json.loads(Path(p).read_text()) for p in paths])


# Job records

def record(job, files, supplier, material):
    """Bind the measured files to a job. New measurements clear what was accepted for the old ones."""
    path = job/'review.json'
    review = json.loads(path.read_text())
    if review.get('job_type') != 'sheet_metal':
        raise ValueError('Not a sheet metal job')
    inputs = []
    for name in files:
        target = (job/name).resolve()
        if not target.is_relative_to(job.resolve()) or not target.is_file():
            raise ValueError('Keep the measurement files inside the job')
        inputs.append(dict(file=target.relative_to(job.resolve()).as_posix(), sha256=sha(target)))
    report = evaluate(profile(supplier), load([job/i['file'] for i in inputs]), material)
    old = review.get('sheet') if isinstance(review.get('sheet'), dict) else {}
    now = dict(supplier=supplier, material=material, inputs=inputs)
    same = all(old.get(k) == v for k, v in now.items())
    review['sheet'] = now | dict(accepted=old.get('accepted', {}) if same else {})
    write(path, review)
    write(job/'sheet-check.json', report)
    return report


def problems(saved, artifact):
    """Repeat the check from the bound files for the review gate. Returns errors and notices."""
    if not isinstance(saved, dict) or not saved.get('inputs'):
        return ['measure the sheet and check it against a supplier profile. Run python3 -m dtp sheet record JOB'], []
    try:
        paths = []
        for item in saved['inputs']:
            path = artifact(item['file'])
            if not path or sha(path) != item['sha256']:
                return ['sheet measurements are missing or changed. Record them again'], []
            paths.append(path)
        report = evaluate(profile(saved.get('supplier')), load(paths), saved.get('material'))
    except (ValueError, KeyError, TypeError, OSError) as exc:
        return [f'sheet check failed — {exc}'], []
    accepted = saved.get('accepted') if isinstance(saved.get('accepted'), dict) else {}
    errors, notices = [], list(report['notes'])
    for row in report['results']:
        if row['result'] == 'pass':
            continue
        text = f"{row['id']} {row['result']}"
        if 'measured' in row:
            text += f" — measured {row['measured']}, limit {row['limit']}"
        if row.get('detail'):
            text += f" — {row['detail']}"
        item = accepted.get(row['id'])
        # Official limits must be obeyed, so a failed one always needs a design change. Where the supplier's own
        # statement gives no verdict its answer must be on file. Advice needs a reason. The result never becomes a pass.
        official = row['status'] == 'official'
        if official and row['result'] == 'fail':
            errors.append(text+'. Official limit, change the design')
        elif (isinstance(item, dict) and isinstance(item.get('reason'), str) and item['reason'].strip()
                and (not (official or row.get('needs_answer')) or artifact(item.get('evidence')))):
            notices.append(f"{text}. Accepted, not passed — {item['reason'].strip()}")
        else:
            errors.append(text+('' if official else f" ({row['status']})"))
    notices.append('Not checked — '+', '.join(report['not_checked']))
    return errors, notices


def main(argv=None):
    parser = argparse.ArgumentParser(prog='python3 -m dtp sheet', description=__doc__)
    commands = parser.add_subparsers(dest='action', required=True)
    check = commands.add_parser('check', help='Check measurement files without a job')
    save = commands.add_parser('record', help='Check measurement files in a job and bind them to its review')
    save.add_argument('job')
    for command in (check, save):
        command.add_argument('files', nargs='+', help='JSON replies or the results of a headless build')
        command.add_argument('--supplier', required=True, help='Profile name in dtp/suppliers')
        command.add_argument('--material')
    args = parser.parse_args(argv)
    try:
        if args.action == 'record':
            if not re.fullmatch(JOB, args.job) or not (ROOT/'jobs'/args.job/'review.json').is_file():
                raise ValueError('Expected an existing job name')
            result = record(ROOT/'jobs'/args.job, args.files, args.supplier, args.material)
        else:
            result = evaluate(profile(args.supplier), load(args.files), args.material)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(not result['complete'])
