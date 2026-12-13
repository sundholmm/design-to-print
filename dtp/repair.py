"""Bounded missing-divider correction on fresh, private tray revisions. No dispatch."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import re
import shutil
import subprocess
import zipfile

import shapely as geo
import workflow
from . import dividers, layers, local, profiles, redesign, studio
from .organizer import Brief, DividerBrief, measure, record_errors
from .paths import ROOT
from .redesign import write


def read(path):
    return json.loads(path.read_text())


def verified(job):
    def artifact(key):
        path = job/key
        if path.parent!=job or path.is_symlink() or not path.is_file():
            raise ValueError('Expected regular revision evidence')
        return path
    review = read(artifact('review.json'))
    errors = record_errors(review['geometry_record'],review['revision'],job.name,artifact,workflow.digest)
    if errors or review['fit_plan']!=dict(kind='standalone',interfaces=[]):
        raise ValueError('Require a verified standalone tray revision')
    facts = read(job/'requirements.json')
    brief = DividerBrief(**facts) if 'divider' in facts else Brief(**facts)
    center = round(read(job/'measurements.json')['openings_mm'][1],3)
    if any(brief.deficits(brief.layout(center))):
        raise ValueError('Source openings do not meet the locked minima')
    data = (job/'model.stl').read_bytes()
    observation = measure(data,brief,center)
    return review,brief,center,data,observation


def clone(source, job, review):
    workflow.init(job)
    files = review['geometry_record']['files']
    for key in (*files,'brief.md'):
        shutil.copyfile(source/key,job/key)
    target = read(job/'review.json')
    target.update(revision=job.name,fit_plan=review['fit_plan'],
                  geometry_record=dict(pattern='tray-v1',revision=job.name,files=files))
    write(job/'review.json',target)


def check_profile(settings):
    profile = local.context(ROOT)
    if missing := local.missing(profile):
        raise ValueError('Missing profile fields: '+', '.join(missing))
    installed = profiles.discover(profile)
    # This is the selected plate for offline slicing. Actual installation is unobserved.
    installed.update(plate=[profile['plate']],plate_source='saved profile, physical check pending')
    match = profiles.compare(profile,installed,project=profiles.effective(settings))
    if not match['matched']:
        raise ValueError('Studio project, installed presets and saved profile must match')
    expected = installed.get('machine_evidence',{})
    if len(expected)!=3 or profiles.machine_evidence(settings)!=expected:
        raise ValueError('Bed dimensions or machine start/end code differ from installed preset')
    if settings.get('wall_generator') not in ('classic','arachne'):
        raise ValueError('Unsupported wall generator')
    if settings.get('enable_support') not in ('0',False):
        raise ValueError('Use a support-free tray template')
    return profile,installed


def studio_result(job):
    """Read Studio metadata before attempting any correction, including a fill retry."""
    path = job/'result.json'
    if not path.is_file():
        return None,['Studio result missing. Verify slice completion and warnings.']
    raw = path.read_bytes()
    result = json.loads(raw)
    plate, = result['sliced_plates']
    if result['return_code'] != 0 or str(plate['id']) != '1':
        raise ValueError('Studio did not finish plate 1')
    notes = ['Studio plate warning. Inspect result.json.'] if plate['warning_message'] else []
    return sha256(raw).hexdigest(),notes


def assess(job, profile, settings, origin, observed, probe_layer):
    project,editable,project_hash = studio.archive(job/(job.name+'.3mf'),False)
    sliced,actual,digest = studio.archive(job/(job.name+'.gcode.3mf'),True)
    data = (job/'model.stl').read_bytes()
    if (editable!=settings or actual!=settings or studio.geometry(project,data)!=origin
            or studio.geometry(sliced,data)!=origin or workflow.digest(job/'model.stl')!=observed['mesh']['sha256']):
        raise ValueError('Changed process, placement or geometry')
    if (job/'inspection.json').exists():
        studio.check_receipt(read(job/'inspection.json'),digest,profile)
    gcode = sliced[studio.PLATE].decode()
    if (job/'plate_1.gcode').exists() and (job/'plate_1.gcode').read_bytes()!=sliced[studio.PLATE]:
        raise ValueError('Embedded and external G-code disagree')
    lines = set(gcode.splitlines())
    for key in ('layer_height','initial_layer_print_height','outer_wall_line_width','wall_generator'):
        if f'; {key} = {settings[key]}' not in lines:
            raise ValueError('Missing or conflicting G-code setting: '+key)
    diagnostics,notes = studio_result(job)
    checks = dividers.inspect(gcode,origin,observed,settings)
    if probe_layer is None:
        probe_layer = (checks['missing'][0][0] if checks['missing'] else
                       checks['observations'][len(checks['observations'])//2]['layer'])
    out = layers.run(job.name,1,[probe_layer],origin[:2],.05,footprints=True)
    report = read(out/'layers.json')
    if (report['files'][job.name+'.gcode.3mf']!=digest or report['files'][job.name+'.3mf']!=project_hash
            or report['files']['model.stl']!=observed['mesh']['sha256'] or not report['studio']
            or not report['profile']['matched']):
        raise ValueError('Incomplete or changed slice provenance')
    if (job/'slice.log').is_file():
        log = (job/'slice.log').read_text(errors='replace')
        if re.search(r'\[(error|warning|fatal)\]|Invalid T command',log,re.I):
            notes.append('Studio diagnostic. Inspect slice.log.')
    checks.update(revision=job.name,plate=1,sha256=digest,project_sha256=project_hash,
                  mesh_sha256=observed['mesh']['sha256'],warnings=notes,studio_result_sha256=diagnostics)
    write(job/'dividers.json',checks)
    review = read(job/'review.json')
    review.update(plate=1,sliced_file=job.name+'.gcode.3mf',sha256=digest,
                  limitations=['Divider path study only. Check actual slice, seam, finish and physical fit.',*notes],
                  divider_report=workflow.digest(job/'dividers.json'),
                  layer_report=dict(file=str((out/'layers.json').relative_to(job)),sha256=workflow.digest(out/'layers.json')))
    write(job/'review.json',review)
    return dict(sha256=digest,project_sha256=project_hash,studio=report['studio'],missing=checks['missing'],
                pocket_layers=len(checks['observations']),layer=probe_layer,estimates=report['estimates'],
                preview=str((out/f'layer-{probe_layer}.png').relative_to(job)),pending=report['pending']+notes)


def retry_bottom(job,profile,settings,origin,obs,probe_layer=None):
    """Change one fill strategy on a new copy after a verified first-layer defect."""
    if settings.get('bottom_surface_pattern')!='monotonic':
        raise ValueError('Bottom trial requires a monotonic baseline')
    original_hash,warnings = studio_result(job)
    review,_,_,_,verified_obs = verified(job)
    if verified_obs['mesh']['sha256']!=obs['mesh']['sha256']:
        raise ValueError('Baseline geometry changed')
    project = job/(job.name+'.3mf')
    files,original,digest = studio.archive(project,False)
    before = layers.run(job.name,1,[1],origin[:2],.05,footprints=True)
    baseline = read(before/'layers.json')
    footprint = baseline['layers'][0].get('rectangular_base')
    if (original!=settings or digest!=baseline['files'][project.name] or not footprint
            or footprint['residual']['missing_mm2']<=1e-5 or footprint['residual']['excess_mm2']>1e-5
            or not baseline['profile']['matched'] or check_profile(settings)[0]!=profile):
        raise ValueError('Unresolved footprint or changed profile. Inspect the first layer.')
    trial = job.with_name(job.name+'-rings')
    revised = dict(settings,bottom_surface_pattern='concentric')
    _,installed = check_profile(revised)
    clone(job,trial,review)
    write(trial/'installed.json',installed)
    studio.slice_project(trial,files,revised)
    result = assess(trial,profile,revised,origin,obs,probe_layer)
    if not (trial/'result.json').is_file():
        raise ValueError('Missing Studio result')
    result['pending'].extend('Baseline — '+w for w in warnings)
    result['baseline'] = dict(reason='First layer does not cover the expected solid bottom',
                              studio_result_sha256=original_hash,warnings=warnings,
                              job=job.name,files=baseline['files'],footprint=footprint)
    return trial,result


def run(name,source,max_divider=None,attempts=2,retry_fill=False):
    if any(not isinstance(v,str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,48}',v)
           for v in (name,source)):
        raise ValueError('Use simple study and source names')
    if type(attempts)!=int or not 1<=attempts<=4:
        raise ValueError('Use one to four total slice attempts')
    if max_divider is not None and (type(max_divider) not in (int,float)
            or not .1<=max_divider<=500 or round(max_divider,3)!=max_divider):
        raise ValueError('Use a maximum divider of 0.1–500 mm on a 0.001 mm grid')
    jobs = ROOT/'jobs'
    summary,original = jobs/name,jobs/source
    if jobs.is_symlink() or original.is_symlink() or not original.is_dir():
        raise ValueError('Use a local source job')
    workflow.init(summary)
    result = dict(job=name,source=source,max_divider_mm=max_divider,budget=attempts,
                  attempts=[],print_ready=False)

    def finish(status,reason):
        result.update(status=status,reason=reason)
        write(summary/'result.json',result)
        lines = ['# Tray divider study',reason,'The exterior, floor, centre opening and side minima stay fixed.',
                 'The test counts missing divider paths by layer. Physical performance remains untested.']
        for item in result['attempts']:
            lines.append(f"## {item['job']} · {item['divider_mm']:g} mm")
            if 'missing' in item:
                lines.append(f"{len(item['missing'])} missing divider and layer pairs. "
                             f"Openings in mm: {item['openings_mm']}. Slice SHA-256 `{item['sha256']}`.")
                lines.append(f"![Commanded paths]({item['job']}.png)")
                lines.extend(item['pending'])
        (summary/'report.md').write_text('\n\n'.join(lines)+'\n')
        return result

    try:
        if any(f.is_symlink() for f in original.iterdir()):
            raise ValueError('Use a local revision without linked files')
        review,brief,center,data,_ = verified(original)
        project = original/(source+'.3mf')
        if not project.is_file():
            raise ValueError('Missing trusted editable Studio project '+project.name)
        if (original/'features.json').exists():
            raise ValueError('Additional feature constraints require a separate registration and review')
        template,settings,template_hash = studio.archive(project,False)
        origin = studio.geometry(template,data)
        if abs(origin[2])>.0001:
            raise ValueError('Tray must sit directly on the bed')
        profile,installed = check_profile(settings)
        width = float(settings['outer_wall_line_width'])
        if max_divider is not None and max_divider < brief.partition:
            raise ValueError('The maximum is below the existing divider thickness')
        result.update(template_sha256=template_hash,locked=dict(asdict(brief),center=center))
        result['locked'].pop('divider',None)
        write(summary/'requirements.json',result['locked'])
        (summary/'brief.md').write_text((original/'brief.md').read_text()+
            f'\nDivider study. Maximum permitted thickness in mm: {max_divider}. Centre fixed at {center:g} mm.\n')
        probe_layer = None
        prior = None
        for i in range(attempts):
            job = jobs/(name+'-base' if i==0 else f'{name}-step{i}-r1')
            item = dict(job=job.name,divider_mm=brief.partition,parent=source if i==0 else prior['job'])
            result['attempts'].append(item)
            finish('running','Waiting for independent geometry and sliced path checks.')
            if i==0:
                clone(original,job,review)
            else:
                build = redesign.run(f'{name}-step{i}',brief,seed=center,attempts=1)
                if build.get('selected')!=job.name:
                    return finish(build['status'],build['reason'])
            _,actual,measured,stl,obs = verified(job)
            if actual!=brief or measured!=center:
                raise ValueError('CAD revision changed locked inputs')
            item.update(mesh_sha256=obs['mesh']['sha256'],openings_mm=obs['openings_mm'])
            if check_profile(settings)!=(profile,installed):
                raise ValueError('Changed installed presets or saved profile')
            write(job/'installed.json',installed)
            existing = original/(source+'.gcode.3mf')
            if not i and existing.exists():
                if (str(review['plate'])!='1' or review['sliced_file']!=existing.name
                        or review['sha256']!=workflow.digest(existing)):
                    raise ValueError('Stale or unbound source plate. Check review.json')
                shutil.copyfile(original/(source+'.3mf'),job/(job.name+'.3mf'))
                shutil.copyfile(existing,job/(job.name+'.gcode.3mf'))
                for key in ('inspection.json','plate_1.gcode','slice.log','result.json'):
                    if (original/key).exists():
                        shutil.copyfile(original/key,job/key)
                if 'divider_report' in review:
                    prior_path = original/'dividers.json'
                    if workflow.digest(prior_path)!=review['divider_report']:
                        raise ValueError('Changed source divider report')
                    saved = read(prior_path)
                    if (saved['sha256']!=review['sha256'] or saved['project_sha256']!=template_hash
                            or saved['mesh_sha256']!=item['mesh_sha256']):
                        raise ValueError('Changed source divider inputs')
                    if ('studio_result_sha256' in saved and
                            saved['studio_result_sha256'] != studio_result(job)[0]):
                        raise ValueError('Changed source Studio result')
            else:
                if not i and (review['sha256'] or review['sliced_file']):
                    raise ValueError('Missing declared source slice')
                files = studio.remesh(template,data,stl) if i else template
                studio.slice_project(job,files,settings)
                if not (job/'result.json').is_file():
                    raise ValueError('Missing Studio result')
            if workflow.digest(project)!=template_hash:
                raise ValueError('Source project changed during study')
            if not i and existing.exists() and workflow.digest(job/(job.name+'.gcode.3mf'))!=review['sha256']:
                raise ValueError('Source slice changed while copying')
            try:
                item.update(assess(job,profile,settings,origin,obs,probe_layer))
            except dividers.FootprintError:
                if retry_fill is not True or i:
                    raise
                job,outcome = retry_bottom(job,profile,settings,origin,obs,probe_layer)
                item.update(job=job.name,**outcome)
                settings = dict(settings,bottom_surface_pattern='concentric')
            probe_layer = item['layer']
            shutil.copyfile(job/item['preview'],summary/(job.name+'.png'))
            missing = set(map(tuple,item['missing']))
            if prior:
                if prior['sha256']==item['sha256'] or prior['mesh_sha256']==item['mesh_sha256']:
                    return finish('mismatch','Expected a fresh mesh and slice after changing geometry.')
                if prior['studio']!=item['studio'] or prior['pocket_layers']!=item['pocket_layers']:
                    return finish('mismatch','Studio version or layer count changed.')
                if not missing < set(map(tuple,prior['missing'])):
                    return finish('no_improvement','The defect persisted or a new missing path appeared.')
            if not missing:
                result['selected'] = job.name
                return finish('paths_recovered' if i else 'no_defect',
                              'Both divider paths span the sampled interior on every pocket layer. Review remains pending.')
            if max_divider is None or not isinstance(brief,DividerBrief):
                return finish('locked','Divider thickness is fixed. No revision made.')
            candidate = dividers.wider(brief,center,width,max_divider)
            if candidate is None:
                return finish('infeasible','No room to widen within the declared limit and side minima.')
            item['proposed_divider_mm'] = candidate.partition
            item['prediction'] = 'Increase width to recover missing extrusion while keeping the centre fixed.'
            prior,brief = item,candidate
        return finish('budget','Attempt limit reached with unresolved missing paths.')
    except KeyboardInterrupt:
        return finish('interrupted','Stopped. Earlier revisions are preserved.')
    except FileExistsError:
        return finish('collision','Revision already exists. Choose a fresh study name.')
    except (OSError,subprocess.SubprocessError) as exc:
        return finish('tool_failure',type(exc).__name__+' during file, CAD or Studio operation.')
    except (ValueError,TypeError,KeyError,AttributeError,IndexError,zipfile.BadZipFile,
            studio.ET.ParseError,geo.errors.GEOSException) as exc:
        return finish('blocked',str(exc))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('name')
    parser.add_argument('source')
    parser.add_argument('--max-divider',type=float)
    parser.add_argument('--attempts',type=int,default=2)
    parser.add_argument('--retry-fill',action='store_true')
    try:
        result = run(**vars(parser.parse_args()))
        print(json.dumps(result,indent=2))
        raise SystemExit(int(result['status'] not in ('paths_recovered','no_defect')))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
