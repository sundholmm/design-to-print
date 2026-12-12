"""Common-scale plan views of verified rectangular sections, in millimetres."""
from PIL import Image, ImageDraw

from .preview import font


def comparison(brief, attempts):
    image = Image.new('RGB', (1200, 620), '#f5f6f1')
    pen = ImageDraw.Draw(image)
    ink, muted, green, red = '#112f37', '#47626a', '#006f65', '#ae4029'

    def label(x,y,value,size=20,color=ink,bold=False,anchor='lm'):
        pen.text((x,y), value, fill=color, font=font(size,bold), anchor=anchor)

    label(44,50,'Pocket widths',36,ink,True)
    label(44,94,f'Fixed envelope    {brief.length:g} × {brief.width:g} × {brief.height:g} mm'
                f'       /       Walls    {brief.wall:g} mm       /       Floor    {brief.floor:g} mm',21,muted)
    scale = min(493/brief.length, 324/brief.width)
    for i, item in enumerate([attempts[0], attempts[-1]]):
        x = 311+i*578
        label(x-247,150,'Initial layout' if not i else 'Revised layout',23,ink,True)
        color = red if any(item['deficits']) else green
        label(x+246,150,f"Center minimum   {brief.center_min:g} mm",17,color,True,'rm')
        left, top = x-scale*brief.length/2, 341-scale*brief.width/2
        pen.rectangle((left,top,left+scale*brief.length,top+scale*brief.width),fill=ink)
        for span, width, deficit in zip(item['pockets_mm'],item['observed'],item['deficits']):
            x0,y0,x1,y1=span
            cx = left+scale*(x0+x1)/2
            box = (left+scale*x0, top+scale*y0, left+scale*x1, top+scale*y1)
            pen.rectangle(box,fill='#ffdbcb' if deficit else '#ceebe3')
            if width*scale >= 80 and (y1-y0)*scale >= 40:
                label(cx,341,f'{width:g}',23,red if deficit else green,True,'mm')
        label(x,534,'   /   '.join(f'{v:g}' for v in item['observed'])+' mm',21,color,True,'mm')
    pen.line((44,567,1156,567),fill='#b6cbc4')
    label(44,592,'Measured STL sections at a common scale. Nominal geometry only. Physical clearances remain untested.',18,muted)
    return image
