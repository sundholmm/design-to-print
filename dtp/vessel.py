"""Standalone open desk cups. Outside span, height, wall and bottom in mm."""
import json
import math
from dataclasses import dataclass, asdict, replace

from . import cad, mesh
from .redesign import command, write


@dataclass(frozen=True)
class Cup:
    shape: str
    span: float
    height: float
    wall: float
    floor: float

    def __post_init__(self):
        if self.shape not in ('round','square') or any(
                type(v) not in (int,float) or not 1 <= v <= 300 or round(v,3) != v
                for k,v in asdict(self).items() if k != 'shape'):
            raise ValueError('Use round or square and 1–300 mm on a 0.001 mm grid')
        if self.inside < 5 or self.height-self.floor < 1:
            raise ValueError('Leave at least 5 mm of opening and 1 mm of depth')

    @property
    def inside(self):
        return round(self.span-2*self.wall,3)

    @property
    def volumes(self):
        scale = math.pi/4 if self.shape == 'round' else 1
        blank = scale*self.span**2*self.height
        return [blank, blank-scale*self.inside**2*(self.height-self.floor)]

    def script(self):
        commands = [dict(command='parameters.add',params=dict(name='bottom' if k=='floor' else k,expression=f'{v} mm'))
                    for k,v in asdict(self).items() if k != 'shape']
        for cut in (False,True):
            d = 'span-2*wall' if cut else 'span'
            h = 'height-bottom+1 mm' if cut else 'height'
            z = 'bottom' if cut else 0
            params = (dict(operation='cut',targets=['Cup'],name='Opening') if cut else
                      dict(operation='new',body_name='Cup',name='Blank'))
            if self.shape == 'round':
                op = 'solid.cylinder'
                params.update(base=[0,0,z],diameter=d,height=h)
            else:
                op = 'solid.box'
                params.update(corner=['-('+d+')/2','-('+d+')/2',z],length=d,width=d,height=h)
            commands.append(dict(command=op,params=params))
        return dict(commands=commands)

    def verify(self, body, data):
        from .support import cut, triangles
        size = [self.span,self.span,self.height]
        volume = self.volumes[-1]
        if (body['name'] != 'Cup' or abs(body['volume_mm3']-volume) > .001
                or math.dist(body['bbox']['min'],[-self.span/2]*2+[0]) > .0001
                or math.dist(body['bbox']['max'],[self.span/2]*2+[self.height]) > .0001):
            raise ValueError('Unexpected cup body, volume or bounds')
        report = mesh.inspect(data,size,.05,volume,volume*.005)
        if report['errors']:
            raise ValueError(str(report['errors']))
        tri = triangles(data)
        base = cut(tri,self.floor/2)
        ring = cut(tri,(self.floor+self.height)/2)
        if (base.geom_type != 'Polygon' or ring.geom_type != 'Polygon' or base.interiors
                or len(ring.interiors) != 1 or base.exterior.hausdorff_distance(ring.exterior) > .025):
            raise ValueError('Expected continuous base and one opening')
        inner = ring.interiors[0]
        for contour,d in [(inner,self.inside),(base.exterior,self.span)]:
            if max(abs(abs(v)-d/2) for v in contour.bounds) > .025:
                raise ValueError('Wrong section size')
            if self.shape == 'round':
                if any(abs(math.hypot(*p)-d/2) > .025 for p in contour.coords):
                    raise ValueError('Unexpected radial deviation')
            elif not contour.equals(contour.envelope.exterior):
                raise ValueError('Unexpected square section')
        return dict(body=body,mesh=report,opening_mm=inner.bounds[2]-inner.bounds[0],
                    wall_mm=inner.distance(ring.exterior),base_mm2=base.area)

    def build(self, job):
        script = self.script()
        write(job/'model.json',script)
        write(job/'blank.json',dict(commands=script['commands'][:-1]))
        blank, = cad.bodies(json.loads(command('run',job/'blank.json','--param-check','strict'))).values()
        if abs(blank['volume_mm3']-self.volumes[0]) > .001:
            raise ValueError('Unexpected blank volume')
        trial = replace(self,height=round(self.height+(.5 if self.height<=299.5 else -.5),3))
        results = dict(solidcraft=command('--version').strip(),blank=blank)
        source = job/'model.json'
        for stem,cup in [('model',self),('trial',trial),('restored',self)]:
            path = job/(stem+'.sc')
            stl = job/(stem+'.stl')
            extra = (['--out',job/'model.step'] if stem=='model' else
                     ['--param',f'height={cup.height} mm'])
            snapshot = json.loads(command('run',source,'--param-check','strict','--chord','0.01',
                                          '--save',path,'--out',stl,*extra))
            body, = cad.bodies(snapshot).values()
            results[stem] = cup.verify(body,stl.read_bytes())
            source = path
            write(job/'measurements.json',results)
        if len({results[s]['body']['faces'] for s in ('model','trial','restored')}) != 1:
            raise ValueError('Topology changed during trial')
        for view in ('top','iso','front','right'):
            command('snapshot',job/'model.sc','--view',view,'--width','720','--height','480',
                    '--no-grid','--no-axes','--out',job/(view+'.png'))
        return results['model']
