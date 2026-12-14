"""Generate Studio variants or compare existing one-plate jobs. No dispatch."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET

import shapely as geo
from PIL import Image, ImageDraw

import workflow
from .local import context, missing
from .paths import ROOT
from . import profiles
from .preview import section, compare, font
from .studio import require_export, VARIABLES, archive, evidence, geometry, slice_project, validate, variants
from .toolpaths import crossings, parse


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+'\n')


def job_path(name):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', name):
        raise ValueError('Use a simple job name')
    path = ROOT/'jobs'/name
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Use a private job directory')
    return path


def probe(area, predicted, segments, y):
    x0, _, x1, _ = area.bounds
    line = geo.LineString([(x0-1,y),(x1+1,y)])
    hits = list(crossings(segments, y))
    intervals = sorted(p.bounds for p in geo.get_parts(area.intersection(line)) if p.length > 1e-6)
    if not intervals:
        raise ValueError(f'No design interval at Y={y:g}. Choose a probe through the feature.')
    features = []
    for left,_,right,_ in intervals:
        span = geo.LineString([(left,y),(right,y)])
        widths = [w for x,w,_ in hits if left <= x <= right]
        features.append(dict(x_mm=[left,right], design_mm=right-left,
                             predicted=predicted.intersection(span).length > 1e-6,
                             widths_mm=widths, retained=bool(widths)))
    return features


def measure(row, data, settings, origin, gcode, probes, cache):
    layers, end = parse(gcode, origin[:2])
    row['T65535'] = end
    if end['command_lines']:
        lines = gcode.splitlines()
        stock = settings['machine_end_gcode']
        end['matches_template'] = all(
            3 <= n <= len(lines)-2 and '\n'.join(lines[n-3:n+2]) in stock
            for n in end['command_lines'])
        if end['after_model'] and end['matches_template']:
            row['warnings'].append('T65535 after model matches a five-line window in the project end code. Firmware behavior unverified.')
        else:
            row['warnings'].append('Unexpected T65535 location or sequence.')
    metrics, views = [], {}
    previous = 0
    for i, layer in enumerate(layers):
        z = previous + .501*(layer.z-previous) - origin[2]
        previous = layer.z
        width = row['width'] if i else float(settings['initial_layer_line_width'])
        key = (z,width)
        if key not in cache:
            shape = section(data,z)
            cache[key] = (shape,compare(shape,0,width)[1])
        shape, predicted = cache[key]
        samples = [probe(shape,predicted,layer.segments,y) for y in probes]
        metrics.append(dict(layer=i+1, z_mm=layer.z, section_mm=z, samples=samples))
        if i in (0,len(layers)//2,len(layers)-1):
            views[i] = (shape,layer)
    counts = {len(s) for l in metrics for s in l['samples']}
    if len(counts) != 1:
        raise ValueError('Section feature count changes. Select probes through constant vertical features.')
    count, = counts
    def retained(key):
        return [i+1 for i in range(count) if all(s[i][key] for l in metrics for s in l['samples'])]
    actual, forecast = retained('retained'), retained('predicted')
    focus = [l['samples'][len(probes)//2][0] for l in metrics]
    annotations = [p['widths_mm'][0] for p in focus if len(p['widths_mm'])==1]
    row.update(layers=len(layers), features=count, predicted=len(forecast), retained=len(actual),
               predicted_indices=forecast, retained_indices=actual,
               disagreement_indices=sorted(set(forecast)^set(actual)),
               first_design_mm=focus[0]['design_mm'], first_width_mm=None, first_error_pct=None)
    if len(annotations)==len(layers):
        row['first_width_mm'] = max(annotations)
        row['first_error_pct'] = max(abs(a/p['design_mm']-1)*100 for a,p in zip(annotations,focus))
    return metrics, [views[i] for i in (0,len(layers)//2,len(layers)-1)]


def figure(records, view, title, path):
    ink, muted, accent = '#122d3b','#415e6e','#b74724'
    h = 232
    image = Image.new('RGB',(1400,190+h*((len(records)+1)//2)), '#eff4f5')
    draw = ImageDraw.Draw(image)
    def label(x,y,msg,size=20,bold=False,color=ink):
        draw.text((x,y),msg,font=font(size,bold),fill=color)
    label(32,18,title,34,True)
    label(32,68,'Grey   STL section      /      Colour   extruding paths      /      Pink dot   first extrusion',21,color=muted)
    for i,(r,panels) in enumerate(records):
        area,layer = panels[view]
        x = 26+682*(i%2)
        y = 110+h*(i//2)
        color = '#166c63' if r['generator']=='arachne' else '#295aa0'
        draw.rounded_rectangle((x,y,x+665,y+h-12),radius=15,fill='white')
        minimum = '   '+r['minimum'] if r['minimum'] else ''
        label(x+16,y+11,f"{r['generator'].title()}{minimum}   /   {r['width']:.2f} mm",22,True,color)
        label(x+407,y+13,f"H {r['height']:.2f}   /   Z {layer.z:.2f} mm",19,True,muted)
        left,bottom,right,top = area.bounds
        scale = min(535/(right-left),120/(top-bottom))
        def xy(p):
            return round(x+330+(p[0]-(left+right)/2)*scale),round(y+107-(p[1]-(top+bottom)/2)*scale)
        for part in sorted(geo.get_parts(area),key=lambda p:-p.envelope.area):
            draw.polygon([xy(p) for p in part.exterior.coords],fill='#cbd5da')
            for hole in part.interiors:
                draw.polygon([xy(p) for p in hole.coords],fill='white')
        for a,b,_,role in layer.segments:
            draw.line([xy(a),xy(b)],fill=color if role=='Outer wall' else '#854b99',width=2)
        u,v = xy(layer.segments[0][0])
        draw.ellipse((u-4,v-4,u+4,v+4),fill='#e54469')
        label(x+15,y+181,f"All layers   {r['retained']}/{r['features']}    ·    Predicted {r['predicted']}",18,True)
        note = f"{r['first_width_mm']:.3f} mm" if r['first_width_mm'] else 'no single line'
        label(x+385,y+181,'Feature 1   '+note,18,True,accent)
    label(32,image.height-61,'Coverage counts require crossings at every probe on every layer. Feature 1 shows the maximum single-line',18,color=muted)
    label(32,image.height-35,'annotation at the central probe. Line thickness on screen is symbolic. No physical widths measured.',18,color=muted)
    image.save(path)


def summarize(out, records, probes):
    rows = [r for r,_ in records]
    write(out/'results.json',dict(probes_y_mm=probes,print_ready=False,results=rows))
    columns = 'job generator width minimum height layers features predicted retained first_design_mm first_width_mm first_error_pct seconds grams length_mm inspected sha256'.split()
    with (out/'comparison.csv').open('w',newline='') as stream:
        writer = csv.DictWriter(stream,columns,extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# Slice comparison', '', '**Engineering review pending. No dispatch.**', '',
             f"Analyzed {sum(r['layers'] for r in rows)} layers. Probe Y values in STL mm: {probes}.",
             'Retention requires a positive extrusion centreline in each sampled interval on every layer.',
             'The fixed-width prediction uses a circular footprint. Widths are Studio annotations, not measurements.',
             '', '| Job | Generator | Width × layer | Minimum | Predicted | Retained | Feature 1 | Time | Mass |',
             '|---|---|---|---|---|---|---|---|---|']
    for r in rows:
        first = f"{r['first_width_mm']:.3f} mm" if r['first_width_mm'] else '—'
        lines.append(f"| [{r['job']}]({r['job']}-layers.json) | {r['generator']} | {r['width']:.2f} × {r['height']:.2f} | "
                     f"{r['minimum'] or '—'} | {r['predicted']} | {r['retained']}/{r['features']} | {first} | "
                     f"{r['seconds']//60}m {r['seconds']%60:02}s | {r['grams']:.4f} g |")
    eligible = [r for r in rows if r['retained']==r['features'] and r['first_error_pct'] is not None]
    if eligible:
        best = min(eligible,key=lambda r:(round(r['first_error_pct'],4),r['seconds'],r['grams']))
        lines += ['', f"**Trial candidate — {best['job']}**. Among complete cases, minimize worst relative "
                  'single-line width error on feature 1 at the central probe, then estimated time and mass. '
                  f"Worst error {best['first_error_pct']:.1f}%. No guarantee of dimensional accuracy."]
    else:
        lines += ['', 'No complete case with a comparable single-line first feature.']
    lines += ['', '## Source files', '', 'Time and mass are Studio estimates. Feature 1 shows the maximum '
              'single-line annotation at the central probe across layers. A dash means no consistent single path.', '']
    for r in rows:
        job = r['job']
        lines.append(f"- {job} — [Editable project](../{job}/{job}.3mf) · "
                     f"[Sliced plate](../{job}/{job}.gcode.3mf) · [Studio log](../{job}/slice.log)")
    lines += ['', '## Outstanding checks', '', 'Check mesh self-intersections, adhesion, interference, strength and plate identity. '
              'Review all warnings and the actual toolpaths before any approval.']
    lines += ['', f"MCP inspection receipts matched for {sum(r['inspected'] for r in rows)} of {len(rows)} slices.",'']
    for r in rows:
        notes = r['warnings'] + ([] if r['inspected'] else ['MCP inspection pending'])
        if notes:
            lines.append(f"- {r['job']} — " + ' '.join(notes))
    panels = sorted(records,key=lambda item:(item[0]['height'], item[0]['generator']!='classic',
                                      -int((item[0]['minimum'] or '0').strip('%')), -item[0]['width']))
    for ix,title in [(0,'First'),(1,'Middle'),(-1,'Top')]:
        file = title.lower()+'.png'
        figure(panels,ix,title+' layer   /   Studio G-code',out/file)
        lines += ['',f'![{title} layer]({file})']
    (out/'report.md').write_text('\n'.join(lines)+'\n')


def analyze(out, jobs, profile, probes):
    baseline, records, cache = None, [], {}
    for job in jobs:
        r,data,settings,origin,gcode = evidence(job,profile)
        if (job/'variant.json').is_file():
            requested = json.loads((job/'variant.json').read_text())['overrides']
            if any(settings[k]!=v for k,v in requested.items()):
                raise ValueError(f'Studio did not preserve requested settings for {job.name}')
        fixed = {k:v for k,v in settings.items() if k not in VARIABLES}
        identity = (r['mesh_sha256'], origin, r['studio'], fixed)
        if baseline is not None and baseline != identity:
            raise ValueError(f'{job.name} has different geometry, placement, Studio version or controls')
        baseline = identity
        metrics,views = measure(r,data,settings,origin,gcode,probes,cache)
        write(out/(job.name+'-layers.json'),dict(summary=r,layers=metrics))
        records.append((r,views))
    summarize(out,records,probes)


def run(args, profile):
    files, base, template_hash = archive(args.template,False)
    data = args.mesh.read_bytes()
    geometry(files,data)
    installed = profiles.discover(profile)
    # This controlled experiment already requires the operator's confirmed plate.
    installed['plate'] = [profile['plate']]
    matching = profiles.compare(profile,installed,project=profiles.effective(base))
    if not matching['matched']:
        raise ValueError('Missing, ambiguous or incompatible Studio system presets. Review dtp.profiles.')
    if any(len(axis)>24 for axis in (args.widths,args.heights,args.minimums,args.generators)):
        raise ValueError('Limit each axis to 24 choices')
    grid = list(variants(args.widths,args.heights,args.minimums,args.generators))
    if not 1<=len(grid)<=24 or len({tuple(v.items()) for v in grid})!=len(grid):
        raise ValueError('Use 1–24 distinct variants')
    # Fail before launching Studio if the base settings or geometry disagree.
    for change in grid:
        validate(base | change,profile)
    paths = [job_path(f'{args.name}-{i:02}') for i in range(1,len(grid)+1)]
    if any(p.exists() for p in paths):
        raise ValueError('Choose a new experiment name')
    for job,change in zip(paths,grid):
        workflow.init(job)
        (job/'model.stl').write_bytes(data)
        review = json.loads((job/'review.json').read_text())
        review.update(revision=job.name, plate='1', sliced_file=job.name+'.gcode.3mf',
                      limitations=['Experimental slice. Geometry, warnings, physical fit and dispatch remain unapproved.'])
        write(job/'review.json',review)
        write(job/'installed.json',installed)
        write(job/'profile-snapshot.json',matching)
        write(job/'variant.json',dict(template_sha256=template_hash,overrides=change))
        (job/'brief.md').write_text('# Controlled slice variant\n\nSee variant.json for overrides. '
                                    'Keep the original orientation and profile. No physical validation.\n')
        slice_project(job,files,base | change)
        _, _, confirmed, _, _ = evidence(job,profile)
        if confirmed != base | change:
            raise ValueError('Variant has unexpected process settings')
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode',required=True)
    for mode in ('run','compare'):
        cmd = modes.add_parser(mode)
        cmd.add_argument('name')
        cmd.add_argument('--probe-y',nargs='+',type=float,required=True)
        if mode=='compare':
            cmd.add_argument('--jobs',nargs='+',required=True)
        else:
            cmd.add_argument('--mesh',type=Path,required=True)
            cmd.add_argument('--template',type=Path,required=True)
            cmd.add_argument('--widths',type=float,nargs='+',required=True)
            cmd.add_argument('--heights',type=float,nargs='+',required=True)
            cmd.add_argument('--minimums',type=int,nargs='+',default=[85,75,65])
            cmd.add_argument('--generators',choices=['classic','arachne'],nargs='+',default=['classic','arachne'])
    args = parser.parse_args()
    try:
        if args.mode == 'run':
            require_export()
        profile = context(ROOT)
        if missing(profile):
            raise ValueError('Complete the printer profile first')
        if len(args.probe_y)>24 or not all(map(math.isfinite,args.probe_y)) or args.probe_y != sorted(set(args.probe_y)):
            raise ValueError('Supply distinct increasing probe coordinates')
        out = job_path(args.name)
        workflow.init(out)
        (out/'brief.md').write_text('# Controlled comparison\n\nRead report.md and results.json. '
                                   'Each plate belongs to its own job. This folder contains no printable plate.\n')
        jobs = run(args,profile) if args.mode=='run' else [job_path(n) for n in args.jobs]
        if len(set(jobs))!=len(jobs) or len(jobs)>24:
            raise ValueError('Expected up to 24 different jobs')
        analyze(out,jobs,profile,args.probe_y)
        print(out/'report.md')
    except (OSError,ValueError,TypeError,KeyError,IndexError,AttributeError,ET.ParseError,
            subprocess.SubprocessError,zipfile.BadZipFile,geo.errors.GEOSException) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
