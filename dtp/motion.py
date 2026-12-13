"""Straight insertion envelopes for the constant-section synthetic pattern pairs."""
import math

import shapely as geo
from shapely.affinity import translate,scale

import workflow
from .support import cut,triangles


def inspect(job,report):
    params = report['parameters_mm']
    length,wall,gap = (params[k] for k in ('length','wall','gap'))

    def section(part,z):
        path = job.with_name(job.name+'-'+part)/'model.stl'
        if workflow.digest(path)!=report['parts'][part]['sha256']:
            raise ValueError('Assembly source changed')
        return cut(triangles(path.read_bytes()),z)

    def verify(values):
        if not values or any(not math.isclose(x,gap,abs_tol=.025) for x in values):
            raise ValueError('Measured travel clearance differs from the intended gap')

    family = report['family']
    result = dict(physical_fit=False,scope='Rigid aligned translation in the named prismatic pattern only')
    if family=='enclosure':
        # The lid is built upside-down. Rotate about X and centre it on the case.
        gaps = []
        for offset in (.05,3,5.95):
            cap = section('lid',wall+offset)
            cap = translate(scale(cap,yfact=-1,origin=(0,0)),-wall-gap,32+wall+gap)
            cavity, = cap.interiors
            opening = geo.Polygon(cavity)
            shell = section('case',20-offset)
            if not opening.contains(shell):
                raise ValueError('Cap collision before seating')
            gaps.append(shell.distance(cap))
        verify(gaps)
        result.update(axis='-Z',travel_mm=6,section_gaps_mm=gaps,stop='Underside of cap at rim')
    elif family=='slide':
        rail = section('channel',wall+2)
        runner = translate(section('runner',2),0,wall+gap)
        # Convex runner, linear motion. The hull of both endpoints is the complete XY sweep.
        swept = runner.union(translate(runner,length/2,0)).convex_hull
        clearance = swept.distance(rail)
        verify([clearance])
        result.update(axis='+X',travel_mm=length/2,swept_gap_mm=clearance,
                      stop='Open ends. Check axial retention and lift-out.')
    elif family=='snap':
        # The hook moves along its length. Measure the beam and barb at their actual widths.
        hook = section('hook',3)
        keeper, = section('keeper',wall/2).interiors
        def width_at(x):
            return hook.intersection(geo.LineString([(x,-1),(x,11)])).length
        beam,tip = width_at(length/2),width_at(length-1)
        x,y,u,v = keeper.bounds
        verify([(v-y-beam)/2,(u-x-6)/2])
        interference = max(0,tip-(v-y))
        result.update(axis='+X',rigid_interference_mm=interference,
                      estimated_root_strain=1.5*beam*interference/(length-11)**2,
                      scope='Minimum projected overlap and uniform cantilever estimate. Keeper access, '
                            'root stress concentration, flexed passage and retention unverified.')
    else:
        raise ValueError('Unsupported assembly')
    return result
