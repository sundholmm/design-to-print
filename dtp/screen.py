"""Screen one closed, single-shell binary STL in mm. Never change the source."""
import argparse
import json
import math
from pathlib import Path
import re
import tempfile

import numpy as np
from shapely.errors import GEOSException

import workflow
from . import mesh, quality, underside
from .paths import ROOT
from .poses import poses, profiles, roots, unit
from .screen_view import sheet
from .thickness import BoundsTree, summarize
from .support import triangles

MAX_FACES = 200000


def analyze(data, *, minimum=None, line=None, angle=None, spacing=2., tension=None, up=None, crosscheck=False):
    for value in (minimum,line,spacing):
        if value is not None and not (math.isfinite(value) and 1e-6 <= value <= 1e6):
            raise ValueError('Use positive finite dimensions in mm')
    if angle is not None and not 0 <= angle <= 90:
        raise ValueError('Use an angle between 0 and 90 degrees from vertical')
    if tension is not None:
        tension = unit(tension)
    count = int.from_bytes(data[80:84],'little')
    if count > MAX_FACES:
        raise ValueError('Use a binary STL with at most 200,000 faces')
    topology = mesh.checked(data)
    if topology['errors']:
        raise ValueError('Mesh review required: '+', '.join(topology['errors']))
    tree = BoundsTree(triangles(data))
    ids = None
    if crosscheck:
        from .crosscheck import verify
        vertices, ids = np.unique(tree.tri.reshape(-1,3),axis=0,return_inverse=True)
        checks = verify(vertices,ids.reshape(-1,3),topology)
    samples, coarse = tree.paired_samples(spacing)
    info = summarize(tree,samples,spacing,minimum,line)
    baseline = summarize(tree,coarse,spacing*2)
    orientations, maps = poses(tree,angle,tension,up)
    edges = roots(tree,ids)
    report = dict(method='screen-v1', units='mm', scope='advisory', print_ready=False,
                  sha256=topology['sha256'], topology=topology, thickness=info,
                  coarse=baseline, profiles=profiles(tree), root_edges=len(edges),
                  longest_root=edges[0] if edges else None, orientations=orientations,
                  angle_limit_deg=angle, tension_axis=None if tension is None else tension.tolist(),
                  limits=['Non-manifold vertices are not ruled out.',
                          'Samples can miss local minima. Thin readings can be tips or edges.',
                          'No load magnitude, supports, bridges, adhesion, finish or physical strength verified.',
                          'Only listed orientations were evaluated. No printer or build volume assumed.'])
    if crosscheck:
        report['crosscheck'] = checks
    report['ledges'] = underside.planes(data, topology)
    report['advice'] = quality.screen_review(report)
    report['proposals'] = quality.corrections(report)
    return report, tree, samples, maps, edges


def markdown(report):
    wall = report['thickness']
    lines = ['# Geometry review', '', '![Geometry estimate](screen.png)', '',
             *report['advice'], '', '## Measured locations', '']
    if wall['minimum_mm'] is not None:
        lines.append(f"Minimum sampled distance {wall['minimum_mm']:.4f} mm on face {wall['face']} "
                     f"at {np.round(wall['point_mm'],4).tolist()} mm.")
    if report['longest_root']:
        edge = report['longest_root']
        lines.append(f"Longest flagged inside edge from {edge['start_mm']} to {edge['end_mm']} mm.")
    for name,p in report['profiles'].items():
        if p['neck']:
            n = p['neck']
            lines.append(f"{name} = {n['at_mm']:.3f} mm has {n['area_mm2']:.3f} mm² of material, "
                         f"{100*n['reduction_fraction']:.1f}% below the smaller neighboring peak.")
    if 'crosscheck' in report:
        checks = report['crosscheck']
        lines.extend(['## Independent mesh checks',
                      f"SciPy found {checks['shells']} shell. Surface genus {checks['genus']}.",
                      *[f"{name} volume {v:.6f} mm³" for name,v in checks['volumes_mm3'].items()],
                      checks['scope']])
    if 'comparison' in report:
        change = report['comparison']
        lines.extend(['## Revision comparison', change['scope'],
                      'XYZ size change in mm ' + str(change['size_change_mm'])])
        for level in change['levels']:
            lines.append(f"Height {level['z_mm']:.4f} mm — {level['before_mm2']:.3f} → {level['after_mm2']:.3f} mm²")
    if report['proposals']:
        lines.append('## Changes to investigate')
        for proposal in report['proposals']:
            lines.append('- '+proposal['action'].replace('_',' ').capitalize()+' '
                         +proposal.get('up','')+' — '+proposal['check'])
    lines.extend(['','## Limits','',*report['limits'],'','Input SHA-256 `'+report['sha256']+'`'])
    return '\n\n'.join(line for line in lines if line)+'\n'


def source_path(job, file):
    if (not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',job)
            or not re.fullmatch(r'[\w.-]+\.[sS][tT][lL]',file)):
        raise ValueError('Use a job name and a local STL filename')
    path = ROOT/'jobs'/job/file
    if any(p.is_symlink() for p in (path,path.parent,path.parent.parent)) or not path.is_file():
        raise ValueError('Use a regular file inside the job')
    if path.stat().st_size > 84+50*MAX_FACES:
        raise ValueError('File exceeds the 200,000 triangle budget')
    return path


def run(job, file='model.stl', before=None, before_file=None, **options):
    path = source_path(job, file)
    data = path.read_bytes()
    report, tree, samples, maps, edges = analyze(data,**options)
    report.update(job=job, file=file)
    if before_file and not before:
        raise ValueError('Specify the earlier job with --before')
    if before:
        if before == job:
            raise ValueError('Use a distinct earlier job')
        prior = source_path(before, before_file or file).read_bytes()
        topology = mesh.checked(prior)
        if topology['errors']:
            raise ValueError('Earlier mesh failed checks')
        baseline = dict(sha256=topology['sha256'], topology=topology, ledges=underside.planes(prior,topology))
        report['comparison'] = underside.comparison(baseline, report)
        report['proposals'] = quality.corrections(report)
    image = sheet(tree,samples,report,maps)
    out = Path(tempfile.mkdtemp(prefix='screen-',dir=path.parent))
    image.save(out/'screen.png')
    pts, ids, weights, distances = samples
    np.savez_compressed(out/'samples.npz', points_mm=pts, face=ids, area_mm2=weights,
                        distance_mm=distances, **{'angle_'+k: v[0] for k,v in maps.items()},
                        **{'bed_'+k: v[1] for k,v in maps.items()})
    (out/'roots.json').write_text(json.dumps(edges,allow_nan=False)+'\n')
    report['artifacts'] = {name: workflow.digest(out/name) for name in ('screen.png','samples.npz','roots.json')}
    (out/'screen.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    if before:
        (out/'before.stl').write_bytes(prior)
    record = underside.decisions(report, workflow.digest(out/'screen.json'))
    (out/'decisions.json').write_text(json.dumps(record,indent=2)+'\n')
    (out/'report.md').write_text(markdown(report))
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--before',help='Earlier job in the same build pose')
    parser.add_argument('--before-file',help='Earlier STL if renamed')
    parser.add_argument('--file',default='model.stl')
    parser.add_argument('--crosscheck', action='store_true',help='Require Trimesh, SciPy and Manifold3D agreement')
    parser.add_argument('--minimum',type=float,help='Design wall minimum in mm')
    parser.add_argument('--line',type=float,help='Assumed extrusion width in mm for upright walls in +Z')
    parser.add_argument('--angle',type=float,help='Review downward faces steeper than this angle from vertical')
    parser.add_argument('--spacing',type=float,default=2.,help='Square root of maximum sample patch area in mm')
    parser.add_argument('--tension',nargs=3,type=float,help='Known tensile axis in model coordinates')
    parser.add_argument('--up',nargs=3,type=float,help='Additional build direction in model coordinates')
    try:
        print(run(**vars(parser.parse_args())))
    except (ValueError,OSError,GEOSException) as exc:
        parser.error(str(exc))
