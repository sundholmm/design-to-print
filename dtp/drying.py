"""Offline AMS 2 Pro planning from a sanitized four-slot snapshot. No device I/O."""
import re
import json
from .paths import ROOT

SPEC = 'https://store.bblcdn.com/s3/default/02bc9c24b207476a9608a314b8039509/AMS_2_Pro-EN.pdf'
MANUAL = 'https://csm.bblcdn.com/hub/default/eb0dbb24ea55483a8c9d5eead4443b75.pdf'
STANDARD = {'PLA','PETG','PP','SUPPORT FOR PLA/PETG'}
LIMITED = {'ABS','ASA','PET','PA','PC','PVA','BVOH','POM','HIPS','BAMBU PLA-CF',
           'BAMBU PAHT-CF','BAMBU PETG-CF','TPU FOR AMS'}
LIMIT = 65


def material(name):
    if not isinstance(name,str) or not name.strip():
        raise ValueError('Identify the filament family or mark it unknown')
    family = name.strip().upper()
    if family in LIMITED:
        return 'partial_only'
    if family in STANDARD:
        return 'supported'
    return 'unverified'


def hints(text):
    names = re.findall(r'\b(?:Bambu )?(?:PLA|PETG|ABS|ASA|PET|PA\d*|PC|PVA|BVOH|PP|POM|HIPS|TPU|PAHT)(?:[-+][\w-]*| for AMS)?\b',text,re.I)
    return {n:material(n if '-' in n else re.sub('^Bambu ','',n,flags=re.I)) for n in names}


def number(value,low,high):
    if type(value) not in (int,float) or not low<=value<=high:
        raise ValueError(f'Expected a number from {low} to {high}')
    return value


def recipes():
    path = ROOT/'local/ams2-recipes.json'
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError('Use a regular local recipe file')
    if not path.is_file():
        return {}
    data = json.loads(path.read_text())
    if not isinstance(data,dict):
        raise ValueError('Expected recipes keyed by exact grade')
    return data


def plan(slots, target, *, idle=None, drying=None, power_ready=None, vents_clear=None,
         rh_percent=None, air_c=None):
    if type(target)!=int or not 1<=target<=4 or not isinstance(slots,list) or len(slots)!=4:
        raise ValueError('Declare slots 1–4 in order. Use null only for known empty slots.')
    if slots[target-1] is None:
        raise ValueError('Target slot is empty')
    if rh_percent is not None:
        number(rh_percent,0,100)
    if air_c is not None:
        number(air_c,-100,150)
    holds = []
    for state,expected,note in [(idle,True,'Wait for an idle printer and AMS, including refill duties.'),
                                (drying,False,'Check for an existing cycle. Never interrupt it.'),
                                (power_ready,True,'Verify drying power for this printer and AMS configuration.'),
                                (vents_clear,True,'Confirm clear intake and exhaust.')]:
        if state is not None and type(state)!=bool:
            raise ValueError('Use true, false or null for equipment status')
        if state is not expected:
            holds.append(note)
    catalog = recipes()
    rows = []
    for i,spool in enumerate(slots,1):
        if spool is None:
            continue
        if not isinstance(spool,dict) or set(spool)-{'family','grade','spool_max_c','recipe','storage'}:
            raise ValueError('Expected family, optional grade, spool_max_c, storage and recipe')
        support = material(spool.get('family'))
        storage = spool.get('storage','unknown')
        if storage not in ('sealed','exposed','unknown','dried_and_sealed'):
            raise ValueError('Unknown storage history')
        reasons = []
        if support=='partial_only':
            reasons.append('AMS 2 Pro may leave residual moisture. Use a grade-approved alternative for full drying.')
        if support=='unverified':
            reasons.append('Drying compatibility unverified. Check the exact grade and dryer.')
        grade = spool.get('grade')
        if grade is not None and not isinstance(grade,str):
            raise ValueError('Use the exact filament grade name')
        recipe = spool.get('recipe')
        if grade and grade in catalog:
            saved = catalog[grade]
            if (not isinstance(saved,dict) or set(saved)!={'family','recipe'}
                    or saved['family']!=spool['family'] or (recipe and recipe!=saved['recipe'])):
                reasons.append('Saved grade, material or drying recipe conflicts with the snapshot.')
            else:
                recipe = saved['recipe']
        if recipe is not None:
            if not isinstance(recipe,dict) or set(recipe)!={'c','hours','source'}:
                raise ValueError('Supply c, hours and source for an AMS-specific recipe')
            temp = number(recipe['c'],1,200)
            number(recipe['hours'],.01,168)
            if temp>LIMIT:
                reasons.append('Recipe exceeds 65 °C. Do not truncate the temperature.')
            if 'spool_max_c' not in spool or number(spool['spool_max_c'],1,200)<temp:
                reasons.append('Spool heat rating missing or too low.')
        if not recipe or not all(isinstance(s,str) and s.strip() for s in (spool.get('grade'),recipe['source'])):
            reasons.append('Confirm exact grade and sourced AMS temperature and duration.')
        rows.append(dict(slot=i,family=spool['family'],support=support,storage=storage,
                         grade=spool.get('grade'),recipe=recipe,holds=reasons))
    focus = next(r for r in rows if r['slot']==target)
    holds.extend(focus['holds'])
    separate = [r['slot'] for r in rows if r!=focus and
                (r['holds'] or focus['holds'] or r['recipe']!=focus['recipe'] or r['family']!=focus['family']
                 or r['grade']!=focus['grade'])]
    if separate:
        holds.append('Separate incompatible or unverified spools when idle. Recheck all slots.')
    history = {'sealed':'Confirm prior conditioning and seal integrity before relying on storage.',
               'exposed':'Review exposure duration and the exact grade drying requirement before use.',
               'dried_and_sealed':'Check the recorded cycle and seal before considering another cycle.',
               'unknown':'Obtain the storage and drying history or plan a representative sample.'}
    return dict(storage_advice=history[focus['storage']], device='AMS 2 Pro',limit_c=LIMIT,target=target,slots=rows,separate_slots=separate,
                chamber=dict(rh_percent=rh_percent,air_c=air_c,drying=drying),
                note='Air readings cannot establish spool moisture. Review storage, drying history and a sample.',
                action='hold' if holds else 'review_recipe',holds=holds,
                proposed_cycle=None if holds else focus['recipe'],dryness='unknown',
                print_ready=False,sources=[SPEC,MANUAL])
