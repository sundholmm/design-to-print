"""Common-scale view of the original and proposed build orientation."""
from PIL import Image, ImageDraw

from .preview import font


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
