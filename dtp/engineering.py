"""Offline screening calculations. Never substitute these for physical acceptance."""
import argparse
import json
import math
from statistics import median
from pathlib import Path
import re

from . import local
from .paths import ROOT


def positive(*values):
    if not all(local.positive(x) and 1e-6<=x<=1e9 for x in values):
        raise ValueError('Expected positive finite engineering inputs')


def beam(length_mm,width_mm,thickness_mm,force_n,modulus_mpa,concentration=1):
    """Fixed rectangular cantilever, transverse end load, linear elastic small displacement."""
    l,b,t,f,e = length_mm,width_mm,thickness_mm,force_n,modulus_mpa
    positive(l,b,t,f,e,concentration)
    if concentration<1 or l<8*t:
        raise ValueError('Use a slender beam and a stress concentration factor of at least one')
    stress = 6*f*l/(b*t*t)
    displacement = 4*f*l**3/(e*b*t**3)
    return dict(nominal_mpa=stress,local_estimate_mpa=stress*concentration,
                tip_mm=displacement,large_deflection=displacement>.05*l,
                limits='Small-deflection solid beam only. Check actual section, layer direction, creep and root geometry.',
                strength_verified=False)


def fit(opening,insert,*,root=ROOT,conditions=None):
    """Bound signed total clearance. Widen tolerances to include comparable measured errors."""
    tag = local.trial_context(conditions)
    records = local.history(root)
    profile = local.context(root)
    def interval(part):
        feature,pose = part['feature'],part['orientation']
        n,t = part['nominal_mm'],part['tolerance_mm']
        positive(n,t)
        if t>=n or feature not in local.FEATURES or pose not in local.DIRECTIONS:
            raise ValueError('Identify the feature type, its direction to the layers and a symmetric tolerance')
        # Any earlier part teaches this one: same feature type, direction and machine setup, within a size class.
        matches = [r for r in records if r['feature']==feature and r['orientation']==pose
                   and n/2<=r['nominal']<=n*2 and json.loads(r['profile'])==profile and not local.missing(profile)]
        # Keep the conservative envelope even when the process context is unknown.
        # Only give directional advice for explicitly matched trials. Repeated
        # readings of one specimen must not count as independent jobs.
        grouped = {}
        for r in matches:
            if tag and r.get('conditions')==tag:
                grouped.setdefault(r['job'],[]).append(r['deviation_mm'])
        errors = [r['deviation_mm'] for r in matches]
        return dict(low=n+min([-t,*errors]),high=n+max([t,*errors]),
                    observations=[r['id'] for r in matches],
                    matched_ids=[r['id'] for r in matches if tag and r.get('conditions')==tag],
                    matched_jobs=len(grouped),
                    median_error_mm=median(map(median,grouped.values())) if grouped else None)
    a,b = interval(opening),interval(insert)
    low,high = a['low']-b['high'],a['high']-b['low']
    advice = dict(status='pending',reason='Match conditions and measure each feature in at least two jobs.')
    if min(a['matched_jobs'],b['matched_jobs'])>=2:
        bias = round(a['median_error_mm']-b['median_error_mm'],6)
        advice = dict(status='coupon_only',estimated_gap_error_mm=bias,
                      trial_total_gap_change_mm=-bias,
                      reason='Compare the original nominal gap with the opposite of the observed median gap error on a fresh coupon. Keep locked dimensions fixed.')
    return dict(opening=a,insert=b,advice=advice,total_gap_mm=[low,high],centred_per_side_mm=[low/2,high/2],
                possible_contact=low<=0,fit_verified=False,
                trial='Verify material lot, conditioning and process comparability. Test a full-scale coupon.')


def duration(value):
    match = re.fullmatch(r'(?:(\d+)h\s*)?(?:(\d+)m\s*)?(?:(\d+)s)?',value.strip())
    if not match:
        raise ValueError('Expected Studio duration in h m s')
    seconds = sum(int(n or 0)*scale for n,scale in zip(match.groups(),(3600,60,1)))
    positive(seconds)
    return seconds


def compare(candidates,per_kg,per_hour,objective='cost'):
    """Compare equivalent outcomes, including multiple startup and calibration cycles."""
    if objective not in ('cost','seconds','grams','stress_mpa','finish_penalty'):
        raise ValueError('Unknown objective')
    positive(per_kg,per_hour)
    rows = []
    for option in candidates:
        name = option['name']
        if not name or any(row['name']==name for row in rows) or not option['plates']:
            raise ValueError('Name distinct alternatives with at least one plate each')
        grams = seconds = 0
        for plate in option['plates']:
            mass = float(plate['mass_g'])
            positive(mass)
            grams += mass
            seconds += duration(plate['time'])
        row = dict(name=name,grams=grams,seconds=seconds,cost=grams*per_kg/1000+seconds*per_hour/3600,
                   eligible=option.get('constraints_met') is True,assumptions=option.get('settings',{}))
        if 'beam' in option:
            estimate = beam(**option['beam'])
            row.update(beam=estimate,stress_mpa=estimate['local_estimate_mpa'])
            if estimate['large_deflection']:
                row['eligible'] = False
        if 'finish_penalty' in option:
            score = option['finish_penalty']
            if type(score) not in (int,float) or not 0<=score<=10:
                raise ValueError('Use a comparable 0–10 finish penalty')
            row['finish_penalty'] = score
        if objective not in row:
            row['eligible'] = False
        rows.append(row)
    best = min((r[objective] for r in rows if r['eligible']),default=None)
    return dict(options=rows,objective=objective,preferred=[r['name'] for r in rows if r['eligible']
                and math.isclose(r[objective],best)],print_ready=False)


def archive_cost(jobs,per_kg,per_hour,objective='cost'):
    """Read Studio estimates directly from matching archived geometry and machine contexts."""
    from . import studio, profiles
    import workflow
    baseline = None
    candidates = []
    for job in jobs:
        if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]*',job):
            raise ValueError('Use local job names')
        folder = ROOT/'jobs'/job
        paths = [folder/key for key in ('model.stl',job+'.3mf',job+'.gcode.3mf')]
        if any(p.is_symlink() for p in [folder.parent,folder,*paths]):
            raise ValueError('Expected regular files')
        stl,project,slice_file = paths
        editable,settings,_ = studio.archive(project,False)
        sliced,actual,digest = studio.archive(slice_file,True)
        data = stl.read_bytes()
        origin = studio.geometry(editable,data)
        if settings!=actual or studio.geometry(sliced,data)!=origin:
            raise ValueError('Studio geometry, placement or settings changed')
        code = sliced[studio.PLATE].decode()
        def extract(pattern):
            value, = re.findall(pattern,code,re.M)
            return value.strip()
        plate = dict(time=extract(r'^; .*total estimated time: ([^\n]+)'),
                     mass_g=extract(r'^; total filament weight \[g\] : ([\d.]+)'))
        profile = profiles.effective(settings)
        profile.pop('process_preset')
        if local.missing(profile):
            raise ValueError('Missing machine or filament identity')
        signature = (workflow.digest(stl),profile,extract(r'^; BambuStudio (\S+)'),origin)
        if baseline is not None and baseline!=signature:
            raise ValueError('Compare the same mesh, placement, Studio version, printer, plate and material')
        baseline = signature
        keys = ('layer_height','wall_loops','sparse_infill_density','sparse_infill_pattern',
                'seam_position','ironing_type','bottom_surface_pattern','enable_support')
        # Eligibility here means comparable estimates only. No manufacturing decision.
        candidates.append(dict(name=job,plates=[plate],constraints_met=True,
                               settings=dict(sha256=digest,**{k:settings.get(k) for k in keys})))
    if len(candidates)<2 or objective not in ('cost','seconds','grams'):
        raise ValueError('Compare at least two slices by cost, seconds or grams')
    result = compare(candidates,per_kg,per_hour,objective)
    result['lowest_estimate'] = result.pop('preferred')
    result['limits'] = 'Studio estimates only. Check warnings, finish, quality and fit before choosing a process.'
    return result


if __name__=='__main__':
    commands = dict(beam=beam,fit=fit,compare=compare,archives=archive_cost)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=commands)
    parser.add_argument('file',type=Path)
    args = parser.parse_args()
    inputs = json.loads(args.file.read_text())
    if 'root' in inputs:
        parser.error('Use the current workspace')
    print(json.dumps(commands[args.action](**inputs),indent=2,allow_nan=False))
