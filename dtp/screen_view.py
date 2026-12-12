"""Orthographic review sheet. Rasterize the original triangles with a depth buffer."""
import numpy as np
from PIL import Image, ImageDraw

from .poses import unit
from .preview import font

INK, MUTED, TEAL, ALERT = '#112e38', '#526870', '#006c63', '#b13c26'
PAPER = '#f6f7f3'


def view(tri, normals, colors, below=False):
    w, h = 1160, 546
    eye = unit([-.58,.88,-.80 if below else .80])
    right = unit(np.cross([0,0,1],eye))
    rot = np.array([right,np.cross(right,eye),eye])
    projected = tri @ rot.T
    low, high = projected.min(axis=(0,1)), projected.max(axis=(0,1))
    scale = min((w-32)/(high[0]-low[0]),(h-32)/(high[1]-low[1]))
    projected = (projected-(low+high)/2)*scale+[w/2,h/2,0]
    facing = normals @ eye
    colors = (colors*(.63+.37*np.clip(facing,0,1))[:,None]).astype('uint8')
    ids = np.flatnonzero(facing > 1e-8)
    image = np.full((w*h,3),[235,240,238], dtype='uint8')
    depth = np.full(w*h,-np.inf)
    lo = np.ceil(projected[:,:,:2].min(axis=1)).astype(int)
    extent = np.floor(projected[:,:,:2].max(axis=1)).astype(int)-lo+1
    counts = extent.prod(axis=1)[ids]
    cumulative = np.cumsum(counts)
    if len(cumulative) and cumulative[-1] > 80000000:
        raise ValueError('Projected image exceeds raster budget')
    start = 0
    while start < len(ids):
        end = np.searchsorted(cumulative,cumulative[start]+300000,side='right')
        run = counts[start:end]
        face = np.repeat(ids[start:end],run)
        offset = np.arange(len(face))-np.repeat(np.cumsum(run)-run,run)
        start = end
        x = lo[face,0] + offset%extent[face,0]
        y = lo[face,1] + offset//extent[face,0]
        a,b,c = projected[face].transpose(1,0,2)
        dx,dy = x-a[:,0],y-a[:,1]
        b,c = b-a,c-a
        det = b[:,0]*c[:,1]-b[:,1]*c[:,0]
        u = (dx*c[:,1]-dy*c[:,0])/det
        v = (dy*b[:,0]-dx*b[:,1])/det
        z = a[:,2]+u*b[:,2]+v*c[:,2]
        inside = (u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
        pixel = y*w+x
        np.maximum.at(depth,pixel[inside],z[inside])
        show = inside & (depth[pixel]==z)
        image[pixel[show]] = colors[face[show]]
    return Image.fromarray(image.reshape(h,w,3)).resize((w//2,h//2),Image.Resampling.LANCZOS)


def blend(values, a, b):
    return np.array(a)+np.clip(values[:,None],0,1)*np.subtract(b,a)


def sheet(tree, samples, report, maps):
    pic = Image.new('RGB',(1260,866),PAPER)
    pen = ImageDraw.Draw(pic)
    def label(x,y,t,size=18,color=INK,bold=False,anchor='lm'):
        pen.text((x,y),t,font=font(size,bold),fill=color,anchor=anchor)
    def bar(x,y,a,b):
        for i,col in enumerate(blend(np.linspace(0,1,100),a,b)):
            pen.line((x+i,y-6,x+i,y+6),fill=tuple(col.astype(int)))
    label(36,43,'Print orientation & wall thickness',34,INK,True)
    label(1220,44,'GEOMETRY ESTIMATE    /    mm',17,TEAL,True,'rm')
    points, faces, weights, values = samples
    t = np.full(len(tree.tri),np.inf)
    np.minimum.at(t,faces,np.where(np.isfinite(values),values,np.inf))
    known = np.isfinite(t)
    lo = float(t[known].min()) if known.any() else 0
    hi = max(lo+.01,float(np.percentile(t[known],80))) if known.any() else 1
    cool = ([241,196,104],[10,122,126])
    hot = ([255,216,122],[235,81,54])
    colors = blend((t-lo)/(hi-lo),*cool)
    colors[~known] = [164,163,185]
    label(36,98,'Thinnest sample on each face',22,INK,True)
    pic.paste(view(tree.tri,tree.normal,colors),(36,123))
    bar(42,421,*cool)
    label(155,421,f'{lo:.2f} to {hi:.2f}+ mm' if known.any() else 'No valid samples',17)
    pen.rectangle((411,414,425,428),fill=(164,163,185))
    label(436,421,'Unknown',17)
    poses = report['orientations']
    rows = poses['candidates']
    best = poses['shortlist']
    chosen = rows[0] if '+Z' not in best else max(rows,key=lambda r:r['projected_down_mm2'])
    rot = np.array(chosen['rotation'])
    angle,bed = maps[chosen['up']]
    colors = blend(angle/90,*hot)
    colors[angle==0] = [119,160,169]
    colors[bed] = [22,109,99]
    label(644,98,'Underside with '+chosen['up']+' up',22,INK,True)
    pic.paste(view(tree.tri @ rot.T,tree.normal @ rot.T,colors,True),(644,123))
    bar(650,421,*hot)
    label(760,421,'0° to 90° from vertical',17)
    pen.rectangle((1035,414,1049,428),fill=(22,109,99))
    label(1060,421,'Bed contact',17)
    pen.line((36,454,1224,454),fill='#cddad7')
    label(36,490,'Compare build directions',22,INK,True)
    for x,s in [(38,'UP'),(270,'CONTACT mm²'),(465,'OVERHANG mm²'),(623,'HEIGHT mm')]:
        label(x,527,s,15,MUTED,True,'lm' if x==38 else 'rm')
    for i,r in enumerate(rows):
        y = 560+34*i
        if r['up'] in best:
            pen.rounded_rectangle((30,y-16,634,y+16),6,fill='#d8f0e5')
        label(38,y,r['up'],18,TEAL if r['up'] in best else INK,True)
        for x,key in [(270,'contact_mm2'),(465,'projected_down_mm2'),(623,'height_mm')]:
            label(x,y,f'{r[key]:,.2f}',17,INK,False,'rm')
    label(686,490,'Review first',22,INK,True)
    label(686,532,('Try '+', '.join(best)+' up' if best else 'Find a stable bed face'),24,TEAL,True)
    note = 'Green rows are the first poses to check in the slicer.'
    if not best:
        note = 'No candidate has a stable planar base.'
    elif wall_note := report['thickness'].get('design'):
        note = f"{wall_note['below_samples']:,} samples below the {wall_note['limit_mm']:g} mm design limit."
    elif line_note := report['thickness'].get('line'):
        note = f"{line_note['below_samples']:,} upright samples below {line_note['limit_mm']:g} mm in +Z."
    label(686,565,note,17,MUTED)
    wall = report['thickness']
    label(686,616,'Sampled minimum',18,INK,True)
    label(1218,616,f'{lo:.3f} mm' if known.any() else 'Unknown',19,TEAL,True,'rm')
    label(686,652,'Samples without a clear exit',17)
    label(1218,652,f"{wall['unknown']:,} / {wall['count']:,}",17,INK,True,'rm')
    label(686,697,'Potential stress concentrations',18,INK,True)
    label(686,731,f"{report['root_edges']} sharp inside edge segments",17)
    necks = [k for k,p in report['profiles'].items() if p['neck']]
    label(686,765,'Section dips along '+', '.join(necks) if necks else 'No large section dips sampled',17)
    pen.line((36,802,1224,802),fill='#cddad7')
    label(36,831,'Overhang sums downward projections above the bed. Check supports, finish and strength separately.',18,MUTED)
    return pic
