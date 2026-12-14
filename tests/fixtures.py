"""Shared synthetic meshes, Studio archives and G-code. No installed printer, Studio or CAD required."""
from itertools import product
import json
import zipfile

from dtp import mesh, studio
from tests.test_mesh import binary


def partitioned_box(center, partition=3):
    """Open 120 x 80 x 42 mm box with two inner partitions, as a binary STL."""
    # Independent grid fixture. Shared cell faces cancel. Include extra vertical
    # subdivision so a vertex at pocket mid-height is not mistaken for a floor.
    a = 60-center/2
    axes = [[0, 3, a-partition, a, 120-a, 120+partition-a, 117, 120], [0,3,77,80], [0,4,23,42]]
    cells = {c for c in product(range(7), range(3), range(3))
             if not (c[2] and c[1] == 1 and c[0] % 2)}
    triangles = []
    for cell in cells:
        for i, sign in product(range(3), (-1,1)):
            neighbor = list(cell)
            neighbor[i] += sign
            if tuple(neighbor) in cells:
                continue
            quad = []
            for u,v in [(0,0),(1,0),(1,1),(0,1)]:
                idx = list(cell)
                idx[i] += int(sign > 0)
                idx[(i+1)%3] += u
                idx[(i+2)%3] += v
                quad.append(tuple(axis[j] for axis,j in zip(axes,idx)))
            if sign < 0:
                quad.reverse()
            a0,b,c,d = quad
            triangles.extend([(a0,b,c),(c,d,a0)])
    return binary(triangles)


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


def commands(partition,missing=()):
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
            for i,x in enumerate([10.2,52.5-partition/2,87.5+partition/2,129.8]):
                if number>4 and (number,i) in missing:
                    continue
                code.extend([f'G1 X{x} Y10.2','G1 Y89.8 E1'])
    code.extend(f'; {k} = {v}' for k,v in SETTINGS.items())
    return '\n'.join(code)+'\n'
