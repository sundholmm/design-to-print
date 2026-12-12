"""Common-scale detail from measured YZ sections of the three bracket versions."""
import json
from PIL import Image, ImageDraw

from .preview import font


def render(folder, study):
    rows = study['candidates']
    w = 414*len(rows)+48
    canvas = Image.new('RGB',(w,675),'#f5f7f4')
    draw = ImageDraw.Draw(canvas)
    ink, gray, teal, amber = '#102f39','#43616a','#096c62','#eeac46'

    def label(x,y,t,size=18,color=ink,bold=False,anchor='lm'):
        draw.text((x,y),t,fill=color,font=font(size,bold),anchor=anchor)

    label(42,43,'Reinforcing the inside corner',32,ink,True)
    label(42,89,'Same scale   /   YZ section at X = 23.135 mm   /   Added material in gold',18,gray)
    for i,r in enumerate(rows):
        x = 42+i*414
        title = dict(original='Original',fillet='Rounded fillet',chamfer='Straight brace')[r['kind']]
        label(x,145,title,23,ink,True)
        if i:
            label(x+368,145,f"{r['size_mm']:g} mm",18,gray,False,'rm')
        obs = json.loads((folder.parent/r['job']/'measurements.json').read_text())
        panel = Image.new('RGB',(1104,696),'#e2eeeb')
        pen = ImageDraw.Draw(panel)
        def xy(y,z):
            return round(54+60*y),round(656-60*z)
        pen.polygon([xy(y,z) for y,z in obs['profile_mm']],fill=amber)
        pen.polygon([xy(y,z) for y,z in [(0,0),(24,0),(24,4),(4,4),(4,24),(0,24)]],fill=ink)
        canvas.paste(panel.resize((368,232),Image.Resampling.LANCZOS),(x,174))
        for j,(key,value) in enumerate([
            ('Added section',f"{r['section_gain_mm2']:.2f} mm²"),
            ('Added solid volume',f"{r['added_mm3']:.1f} mm³"),
            ('Clear radius at bore',f"{r['access_radius_mm']:g} mm"),
            ('Exposed sections',str(r['exposed_sections']))]):
            label(x,436+32*j,key,17,gray)
            label(x+364,436+32*j,value,17,ink,True,'rm')
        failures = study['ranking']['excluded'].get(r['job'])
        if failures:
            note = ('Below target section gain' if failures == ['section failed'] else
                    'Excluded by '+', '.join(e.split()[0] for e in failures))
        elif r['job'] in study['preferred']:
            note = 'First for review'
        else:
            note = 'Alternative'
        label(x,581,note,18,teal if not failures else '#a63b24',True)
    draw.line((42,612,w-42,612),fill='#b5c8c4')
    label(42,642,'Measured mesh sections. Support needs, strength and physical clearances still require validation.',16,gray)
    canvas.save(folder/'comparison.png')


def orientation(folder, study):
    import numpy as np
    from .poses import face_angles
    from .screen_view import view, blend
    from .support import triangles
    from .thickness import BoundsTree

    pic = Image.new('RGB',(1260,550),'#f5f7f4')
    draw = ImageDraw.Draw(pic)
    ink = '#102f39'
    draw.text((40,24),'Build orientation   /   view from below',font=font(31,True),fill=ink)
    draw.text((40,74),'Green marks bed contact. Warm colours mark downward faces above the bed.',font=font(19),fill=ink)
    for i,r in enumerate([study['candidates'][0],next(r for r in study['candidates']
                                                       if r['job']==study['preferred'][0])]):
        tree = BoundsTree(triangles((folder.parent/r['job']/'model.stl').read_bytes()))
        angles_up = np.array([0.,0.,1.])
        bed,_,angle = face_angles(tree,angles_up)
        colors = blend(angle/90,[255,216,122],[235,81,54])
        colors[angle==0] = [119,160,169]
        colors[bed] = [22,109,99]
        x = 40+600*i
        pic.paste(view(tree.tri,tree.normal,colors,True),(x,110))
        title = 'Original' if not i else 'Proposed'
        draw.text((x,404),f"{title}   /   {r['up']} up",font=font(23,True),fill=ink)
        draw.text((x,445),f"{r['contact_mm2']:,.1f} mm² contact    ·    {r['exposed_sections']} exposed sections",
                  font=font(18),fill=ink)
    draw.text((40,496),f"Geometric sections every {study['interval_mm']:g} mm. Check actual supports and toolpaths in the slicer.",
              font=font(18),fill='#43616a')
    pic.save(folder/'comparison.png')
