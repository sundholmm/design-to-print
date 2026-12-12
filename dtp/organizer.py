"""One standalone organizer pattern. Millimetres, origin at the lower front left."""
from dataclasses import dataclass
import math

from . import cad, mesh

EPS = .0001  # Numerical comparison only. Nominal minima are never reduced.


@dataclass(frozen=True)
class Brief:
    length: float = 120
    width: float = 80
    height: float = 42
    wall: float = 3
    floor: float = 4
    side_min: float = 35
    center_min: float = 35

    def __post_init__(self):
        if not all(type(v) in (int, float) and 1 <= v <= 500 and round(v, 3) == v
                   for v in (getattr(self,k) for k in Brief.__annotations__)):
            raise ValueError('Use 1 to 500 mm, at most three decimal places')
        if self.width - 2*self.wall < 1 or self.height - self.floor < 1:
            raise ValueError('Leave at least 1 mm of clear width and depth')

    @property
    def partition(self):
        return self.wall

    @property
    def available(self):
        return round(self.length - 2*self.wall - 2*self.partition, 3)

    @property
    def largest_center(self):
        return round(self.available - 2*self.side_min, 3)

    def layout(self, center):
        if (type(center) not in (int, float) or not 1 <= center <= round(self.available - 2, 3)
                or round(center, 3) != center):
            raise ValueError('Seed must leave three openings of at least 1 mm')
        side = round((self.available - center)/2, 4)
        return [side, center, side]

    def correction(self, observed):
        # Nearest feasible divider placement, maintaining mirror symmetry.
        return min(self.largest_center, max(self.center_min, round(observed[1], 3)))

    def deficits(self, widths):
        return [max(0, round(limit-value, 5))
                for limit, value in zip([self.side_min, self.center_min, self.side_min], widths, strict=True)]

    def script(self, center):
        self.layout(center)
        params = dict(L=self.length, W=self.width, H=self.height, wall=self.wall,
                      bottom=self.floor, middle=center)
        if isinstance(self, DividerBrief):
            params['divider'] = self.partition
        partition = 'divider' if 'divider' in params else 'wall'
        commands = [dict(command='parameters.add', params=dict(name=k, expression=f'{v} mm'))
                    for k, v in params.items()]
        commands.append(dict(command='parameters.add',
                             params=dict(name='sideGap', expression=f'(L-2*wall-2*{partition}-middle)/2')))
        commands.append(dict(command='solid.box', params=dict(
            length='L', width='W', height='H', corner=[0, 0, 0],
            operation='new', name='Blank', body_name='Tray')))
        for label, x, span in [('Left', 'wall', 'sideGap'),
                               ('Center', f'wall+{partition}+sideGap', 'middle'),
                               ('Right', f'wall+2*{partition}+sideGap+middle', 'sideGap')]:
            commands.append(dict(command='solid.box', params=dict(
                length=span, width='W-2*wall', height='H-bottom+1 mm',
                corner=[x, 'wall', 'bottom'], operation='cut', targets=['Tray'], name=label)))
        return dict(commands=commands)

    def expected(self, center):
        volumes = [self.length*self.width*self.height]
        for gap in self.layout(center):
            volumes.append(volumes[-1] - gap*self.cut_area)
        return dict(size=[self.length, self.width, self.height], volumes=volumes)

    @property
    def cut_area(self):
        return (self.width - 2*self.wall)*(self.height - self.floor)

    def cad_widths(self, stages, center):
        if len(stages) != 4:
            raise ValueError('Expected blank and three pocket stages')
        expected = self.expected(center)
        for i, body in enumerate(stages):
            bodies = cad.bodies(dict(body_count=1, bodies=[body]))
            if (set(bodies) != {'Tray'} or body['faces'] != 6+5*i
                    or abs(body['volume_mm3']-expected['volumes'][i]) > .001):
                raise ValueError('Unexpected CAD stage topology or volume')
            near(body['bbox']['min'], [0]*3, 'CAD origin')
            near(body['bbox']['max'], expected['size'], 'CAD envelope')
        widths = [(a['volume_mm3']-b['volume_mm3'])/self.cut_area for a,b in zip(stages, stages[1:])]
        near(widths, self.layout(center), 'CAD cut widths')
        return widths


@dataclass(frozen=True)
class DividerBrief(Brief):
    """Independent internal wall thickness. Outer perimeter and floor stay fixed."""
    divider: float = 3

    def __post_init__(self):
        super().__post_init__()
        if (type(self.divider) not in (int,float) or not .1 <= self.divider <= 500
                or round(self.divider,3) != self.divider):
            raise ValueError('Use a divider from 0.1 to 500 mm on a 0.001 mm grid')

    @property
    def partition(self):
        return self.divider


def near(values, targets, label):
    if len(values) != len(targets) or any(not math.isclose(x, y, abs_tol=EPS, rel_tol=0)
                                         for x, y in zip(values, targets)):
        raise ValueError(f'{label} differs from design')


def measure(data, brief, center):
    """Recover dimensions from the STL before comparing with the intended layout."""
    from .preview import section
    expected = brief.expected(center)
    volume = expected['volumes'][-1]
    result = mesh.inspect(data, expected['size'], EPS, volume, max(.001, volume*1e-5))
    contacts = mesh.checked(data)
    if contacts['errors']:
        raise ValueError('Contact scan: '+', '.join(contacts['errors']))
    result.update(intersections=contacts['intersections'],unchecked=contacts['unchecked'])
    if result['errors']:
        raise ValueError('Mesh failed inspection: ' + ', '.join(result['errors']))
    near(result['min_mm'], [0]*3, 'Mesh origin')
    near(result['max_mm'], expected['size'], 'Mesh envelope')
    # Only vertical walls and horizontal faces on the base, floor and rim are supported.
    levels, vertices = set(), set()
    for row in mesh.FACET.iter_unpack(memoryview(data)[84:]):
        a, b, c = row[3:6], row[6:9], row[9:12]
        if not any(x == y == z for x,y,z in zip(a,b,c)):
            raise ValueError('Non-orthogonal triangle')
        vertices.update((a[2], b[2], c[2]))
        if a[2] == b[2] == c[2]:
            levels.add(a[2])
    near(sorted(levels), [0, brief.floor, brief.height], 'Base, floor or rim')
    _, floor, height = sorted(levels)
    def interior_z(low, high):
        # A tessellator can subdivide even a flat face. Stay clear of its vertices.
        z = sorted(v for v in vertices if low <= v <= high)
        a,b = max(zip(z,z[1:]), key=lambda pair: pair[1]-pair[0])
        return (a+b)/2

    base_z = interior_z(0, floor)
    base = section(data, base_z)
    if base.geom_type != 'Polygon' or not base.equals(base.envelope):
        raise ValueError('Expected an uninterrupted rectangular base')
    near(base.bounds, [0,0,brief.length,brief.width], 'Base footprint')
    section_z = interior_z(floor, height)
    upper = section(data, section_z)
    if (upper.geom_type != 'Polygon' or len(upper.interiors) != 3
            or not upper.exterior.equals(base.exterior)):
        raise ValueError('Expected three blind pockets inside the same perimeter')
    holes = sorted(upper.interiors, key=lambda ring: ring.bounds)
    if any(not ring.equals(ring.envelope.exterior) for ring in holes):
        raise ValueError('Non-rectangular pocket')
    spans = [ring.bounds for ring in holes]
    widths = [x1-x0 for x0, _, x1, _ in spans]
    walls = [spans[0][0], spans[1][0]-spans[0][2], spans[2][0]-spans[1][2],
             base.bounds[2]-spans[2][2]]
    for _, front, _, back in spans:
        walls.extend([front, base.bounds[3]-back])
    near(walls, [brief.wall,brief.partition,brief.partition]+[brief.wall]*7, 'Dividers or outer walls')
    near(widths, brief.layout(center), 'Exported openings')
    return dict(mesh=result, floor_mm=floor, section_z_mm=section_z,
                pockets_mm=spans, openings_mm=widths, walls_mm=walls,
                base_z_mm=base_z, base_mm2=base.area, section_mm2=upper.area)


def record_errors(record, revision, job_name, artifact, digest):
    import json
    if (not isinstance(record, dict) or record.get('pattern') != 'tray-v1'
            or record.get('revision') != revision or revision != job_name):
        return ['missing or mismatched organizer revision']
    files = record.get('files')
    required = {'requirements.json', 'model.json', 'model.sc', 'model.stl', 'model.step',
                'model-expected.json', 'model-stages.json', 'trial.json', 'trial.stl', 'restored.stl',
                'measurements.json', 'quality.json', 'top.png', 'iso.png', 'front.png', 'right.png'}
    if not isinstance(files, dict) or not required.issubset(files):
        return ['incomplete organizer evidence']
    for name, signature in files.items():
        path = artifact(name)
        if path is None or digest(path) != signature:
            return [f'missing or changed organizer evidence: {name}']
    try:
        report = json.loads(artifact('quality.json').read_text())
        if (isinstance(report, dict) and report.get('sha256') == files['model.stl']
                and report.get('status') == 'nominal_openings_met'):
            return []
    except (ValueError, OSError):
        pass
    return ['unresolved organizer geometry']
