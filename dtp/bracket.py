"""Constrained CAD experiment for the fictional bundled bracket only."""
from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np
import shapely as geo

from . import cad, demo, mesh
from .paths import ROOT
from .redesign import command, write
from .support import cut, triangles

SOURCE = '42e971ef92e4e80718ec57febe1552e742f7135e74e5ac0d223e272418973ae6'
BASE_VOLUME = 8448-50*math.pi
SIZE = [48,24,24]
CENTERS = [(8,14),(40,14)]


@dataclass(frozen=True)
class Constraints:
    access_radius: float = 5.5
    min_gain: float = 3
    max_added: float = 400

    def __post_init__(self):
        if not all(type(v) in (float,int) and math.isfinite(v) and 0 <= v <= 1e6
                   for v in (self.min_gain,self.max_added,self.access_radius)):
            raise ValueError('Expected finite nonnegative limits')
        if not 2.5 <= self.access_radius <= 10:
            raise ValueError('The fixture accepts access radii between 2.5 and 10 mm')


def options(report, limits):
    # A generic finding must be on the known inside edge to trigger this pattern.
    for p in report['proposals']:
        if p['action'] != 'blend':
            continue
        edge = p['edge']
        if all(np.allclose(edge[k][1:], [4,4],atol=.001) for k in ('start_mm','end_mm')):
            room = 10-limits.access_radius-.25
            variants = []
            for kind, factor in [('fillet',1-math.pi/4),('chamfer',.5)]:
                # The smallest 0.1 mm feature meeting the requested section gain.
                size = max(1., math.ceil(math.sqrt(limits.min_gain/factor)*10-1e-9)/10)
                if size <= min(6.,room)+1e-8:
                    variants.append((kind,size))
            return variants
    return []


def expected(kind, size):
    if kind not in ('original','fillet','chamfer'):
        raise ValueError('Unknown bracket variant')
    volumes = [27648,8448,8448-25*math.pi,BASE_VOLUME]
    if kind != 'original':
        gain = size**2*(1-math.pi/4 if kind=='fillet' else .5)
        volumes.append(BASE_VOLUME+48*gain)
    return dict(size=SIZE,volumes=volumes)


def script(kind, size):
    raw = (ROOT/'examples/bracket/model.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE:
        raise ValueError('Bundled bracket has changed. Revalidate the pattern.')
    source = json.loads(raw)
    if kind != 'original':
        commands = source['commands']
        commands.insert(6,dict(command='parameters.add',params=dict(name='rootSize',expression=f'{size} mm')))
        field = 'radius' if kind=='fillet' else 'distance'
        commands.append(dict(command='solid.'+kind,params={'edges':[[24,4,4]],field:'rootSize',
                                                          'name':'Root reinforcement'}))
    return source


def verify(data, kind, size):
    """Check envelope, three bore sections, root profile and actual space for a driver."""
    volume = expected(kind,size)['volumes'][-1]
    result = mesh.inspect(data,SIZE,.001,volume,volume*.001)
    if result['errors'] or not np.allclose(result['min_mm'],[0]*3,atol=.001):
        raise ValueError('Envelope, shell or volume mismatch')
    tri = triangles(data)
    holes = []
    for z in (.17,1.937,3.83):
        shape = cut(tri,z)
        if shape.geom_type != 'Polygon' or len(shape.interiors) != 2 or not shape.exterior.equals(geo.box(0,0,48,24).exterior):
            raise ValueError('Unexpected base or bore count')
        for center,ring in zip(CENTERS,sorted(shape.interiors,key=lambda r:r.bounds)):
            vertices = np.asarray(ring.coords)
            if (np.max(np.abs(np.linalg.norm(vertices-center,axis=1)-2.5)) > .02
                    or abs(ring.distance(geo.Point(center))-2.5) > .02
                    or not np.allclose(geo.Polygon(ring).centroid.coords[0],center,atol=.01,rtol=0)):
                raise ValueError('Bore moved or changed diameter')
            holes.append(dict(z_mm=z, center_mm=list(geo.Polygon(ring).centroid.coords[0]),
                              bounds_mm=list(ring.bounds)))
    # Measure in YZ away from both bores. Compare to the analytic profile.
    side = cut(tri[:,:,[1,2,0]],23.135)
    target = geo.union(geo.box(0,0,4,24),geo.box(0,0,24,4))
    if kind=='fillet':
        corner = geo.box(4,4,4+size,4+size)
        target = target.union(corner.difference(geo.Point(4+size,4+size).buffer(size,quad_segs=128)))
    elif kind=='chamfer':
        target = target.union(geo.Polygon([(4,4),(4+size,4),(4,4+size)]))
    if side.symmetric_difference(target).area > .06 or side.hausdorff_distance(target) > .02:
        raise ValueError('Root profile differs from prediction')
    # The only allowed addition is a full-length, monotonically receding root.
    # Its maximum reach lies at the intersection with the seating plane.
    reach = float(tri[tri[:,:,2]>4.0001,1].max())
    access = 14-max(4+size,reach)
    return dict(mesh=result, bores=holes, profile_mm=list(side.exterior.coords),
                section_gain_mm2=side.area-176, access_radius_mm=access)


def stage(body, volume):
    if (body['name']!='Bracket' or not body['closed'] or abs(body['volume_mm3']-volume)>.001
            or not np.allclose(body['bbox']['min'],[0]*3,atol=.001)
            or not np.allclose(body['bbox']['max'],SIZE,atol=.001,rtol=0)):
        raise ValueError('Unexpected CAD stage')


def build(job, kind, size):
    target = expected(kind,size)
    write(job/'model.json',script(kind,size))
    write(job/'model-expected.json',target)
    demo.rebuild(demo.SOLIDCRAFT,job,'model',target)
    stages = json.loads((job/'model-stages.json').read_text())
    for body, volume in zip(stages,target['volumes'],strict=True):
        stage(body,volume)
    obs = verify((job/'model.stl').read_bytes(),kind,size)
    obs.update(cad_mm3=stages[-1]['volume_mm3'], solidcraft=command('--version').strip())
    if kind != 'original':
        source = job/'model.sc'
        for stem,value in [('trial',round(size-.2,3)),('restored',size)]:
            path,stl = job/f'{stem}.sc',job/f'{stem}.stl'
            result = json.loads(command('run',source,'--param',f'rootSize={value} mm',
                                        '--save',path,'--quality','fine','--out',stl))
            body, = cad.bodies(result).values()
            stage(body,expected(kind,value)['volumes'][-1])
            if body['faces'] != stages[-1]['faces']:
                raise ValueError('Root trial changed face count')
            obs[stem] = verify(stl.read_bytes(),kind,value)
            source = path
        if not obs['trial']['section_gain_mm2'] < obs['section_gain_mm2']:
            raise ValueError('Root parameter has no measured effect')
    write(job/'measurements.json',obs)
    for view in ('iso','front','right','top','back'):
        command('snapshot',job/'model.sc','--view',view,'--width','720','--height','480',
                '--no-grid','--no-axes','--body','Bracket:color=#368782','--out',job/f'{view}.png')
    return obs
