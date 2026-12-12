"""Read a constrained subset of Bambu Studio G-code. No machine commands are sent."""
import math
import re
from dataclasses import dataclass, field


@dataclass
class Layer:
    z: float
    segments: list = field(default_factory=list)
    annotations: list = field(default_factory=list)
    moves: list = field(default_factory=list)


AUX = {'Support','Support interface','Support transition','Brim','Skirt','Prime tower','Wipe tower'}
DETAIL = {'Floating vertical shell','Internal Bridge','Overhang wall','Ironing','Solid infill'}


def parse(gcode, origin, *, review=False):
    """Absolute XY, relative extrusion. Discard custom moves, never guess arc shapes."""
    layers = []
    x = y = width = None
    absolute = relative_e = False
    role = 'Custom'
    object_ids = set()
    terminal = []
    last = 0
    tool = object_id = None
    start = True
    for number, line in enumerate(gcode.splitlines(), 1):
        if line.startswith('; Z_HEIGHT:'):
            z = float(line.split(':', 1)[1])
            if not math.isfinite(z) or z <= (layers[-1].z if layers else 0):
                raise ValueError('Non-increasing layer height')
            layers.append(Layer(z))
            # Studio carries unchanged feature and width annotations across layers.
        elif line.startswith('; FEATURE:'):
            role = line.partition(':')[2].strip()
        elif line.startswith('; OBJECT_ID:'):
            object_id = line.partition(':')[2].strip()
            object_ids.add(object_id)
        elif line.startswith('; LINE_WIDTH:'):
            width = float(line.partition(':')[2])
            if not math.isfinite(width) or width <= 0:
                raise ValueError('Invalid line width')
        cmd = line.partition(';')[0].strip().upper()
        if not cmd:
            continue
        op = cmd.split()[0]
        if re.fullmatch(r'T[0-9]+',op):
            tool = int(op[1:])
            start = True
        if op == 'T65535':
            terminal.append(number)
        if op in ('G90', 'G91'):
            absolute = op == 'G90'
        if op in ('M82', 'M83'):
            relative_e = op == 'M83'
        # Studio uses a one-turn Z hop even with arc fitting disabled.
        # No XY endpoint or E word means it returns to the same XY without depositing.
        if review and cmd == 'G17':
            continue
        if review and op == 'G3' and re.fullmatch(
                r'G3 +Z[0-9]*\.?[0-9]+ +I-?[0-9]*\.?[0-9]+ +J-?[0-9]*\.?[0-9]+ +P1 +F[0-9]+', cmd):
            if layers:
                layers[-1].moves.append(dict(line=number,kind='travel',end=[x,y]))
                start = True
            continue
        if review and layers and role!='Custom' and op.startswith('G') and op not in (
                'G0','G1','G90','G92'):
            raise ValueError(f'Unsupported motion at line {number}')
        if op not in ('G0','G1','G2','G3','G92'):
            continue
        v = {k:float(n) for k,n in re.findall(r'([XYE])([-+]?(?:\d+\.?\d*|\.\d+))', cmd)}
        if not all(map(math.isfinite, v.values())):
            raise ValueError('Nonfinite coordinate')
        if op == 'G92' or absolute:
            u, w = v.get('X',x), v.get('Y',y)
        else:
            u = None if x is None else x + v.get('X',0)
            w = None if y is None else y + v.get('Y',0)
        if review and layers and op != 'G92':
            if len(v)!=sum(cmd.count(k) for k in 'XYE'):
                raise ValueError(f'Ambiguous coordinate at line {number}')
            if role=='Custom' or v.get('E',0)<=0 or (x,y)==(u,w):
                kind = ('custom' if role=='Custom' else 'retract' if v.get('E',0)<0 else
                        'prime' if v.get('E',0)>0 else 'travel')
                layers[-1].moves.append(dict(line=number,kind=kind,end=[u,w]))
                start = True
        if layers and role != 'Custom' and op != 'G92' and 'E' in v:
            if not absolute or not relative_e:
                raise ValueError('Expected G90 and M83 for model extrusion')
            if v['E'] > 0:
                if op in ('G2','G3'):
                    raise ValueError('Extruding arc unsupported. Disable arc fitting for this experiment.')
                if (x,y) != (u,w):
                    if None in (x,y,u,w,width):
                        raise ValueError('Missing position or width annotation')
                    if not (review and role in AUX|DETAIL) and role not in ('Outer wall','Inner wall','Gap infill','Sparse infill',
                                    'Internal solid infill','Top surface','Bottom surface','Bridge'):
                        raise ValueError('Unsupported extrusion role: ' + role)
                    ox, oy = origin
                    layers[-1].segments.append(((x-ox,y-oy),(u-ox,w-oy),width,role))
                    if review:
                        layers[-1].annotations.append(dict(line=number,object=object_id,tool=tool,start=start))
                        start = False
                    last = number
        x,y = u,w
    count = re.search(r'^; total layer number:\s*(\d+)',gcode,re.M)
    if not count or len(layers) != int(count[1]) or not layers or any(not l.segments for l in layers):
        raise ValueError('Missing or incomplete model layers')
    if not review and len(object_ids) > 1:
        raise ValueError('Only single-object slices are supported')
    return layers, dict(command_lines=terminal, after_model=bool(terminal and min(terminal)>last))


def crossings(segments, y):
    """Half-open edge rule counts a vertex once at an ordinary crossing."""
    for (x0,y0),(x1,y1),width,role in segments:
        if min(y0,y1) <= y < max(y0,y1):
            yield x0 + (y-y0)*(x1-x0)/(y1-y0), width, role
