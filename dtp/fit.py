"""Review declared interfaces without inferring physical fit from CAD."""


def problems(plan, artifact):
    if not isinstance(plan, dict):
        return ['missing fit plan']
    kind = plan.get('kind')
    interfaces = plan.get('interfaces')
    if kind == 'standalone' and interfaces == []:
        return []
    if kind not in ('coupon', 'assembly') or not isinstance(interfaces, list) or not interfaces:
        return ['declare standalone, coupon or assembly and list mating interfaces']
    errors = snap_problems(plan, artifact)
    names = set()
    for i, item in enumerate(interfaces, 1):
        name = item.get('name') if isinstance(item, dict) else None
        if not isinstance(name, str) or not name.strip() or name.strip() in names:
            errors.append(f'invalid or duplicate interface {i}')
            continue
        names.add(name.strip())
        if type(item.get('scale')) not in (int, float) or item['scale'] != 1:
            errors.append(f'{name} requires a full-scale interface')
        if not artifact(item.get('spec')):
            errors.append(f'{name} needs parameter and process evidence')
        if kind == 'coupon':
            continue
        if item.get('dimensions') != 'resolved':
            errors.append(f'{name} has unresolved fit dimensions')
        if item.get('result') != 'passed' or not artifact(item.get('observation')):
            errors.append(f'{name} needs a successful physical coupon record')
    return errors


def snap_problems(plan, artifact):
    """Check declared snap sections before slicing and again at final review."""
    import hashlib
    import re

    def number(x):
        return type(x) in (float, int) and 0 < x < 1e9

    if not isinstance(plan, dict) or not isinstance(plan.get('interfaces'), list):
        return []
    errors = []
    for item in plan['interfaces']:
        if not isinstance(item, dict):
            continue
        name = str(item.get('name', ''))
        if 'snap' not in item and not re.search(r'\b(?:snap(?:s|fit|ping)?|clips?|latch(?:es)?)\b', name, re.I):
            continue
        row = item.get('snap')
        if not isinstance(row, dict):
            errors.append(f'{name} needs snap section evidence per docs/reference.md')
            continue
        mesh = artifact(row.get('mesh'))
        if not mesh or mesh.suffix.lower() != '.stl' or hashlib.sha256(mesh.read_bytes()).hexdigest() != row.get('sha256'):
            errors.append(f'{name} needs matching snap mesh')
        for field in ('sections', 'flex_review'):
            if not artifact(row.get(field)):
                errors.append(f'{name} needs {field} evidence')
        mode = row.get('basis')
        if mode not in ('replacement', 'new'):
            errors.append(f'{name} needs replacement or new design basis')
        if mode == 'replacement' and not artifact(row.get('reference')):
            errors.append(f'{name} needs original measurement evidence')
        for field in ('root_width', 'root_thickness', 'hook_width', 'hook_thickness'):
            dim = row.get(field)
            if not isinstance(dim, dict):
                dim = {}
            target, actual, tol = (dim.get(k) for k in ('target_mm', 'cad_mm', 'tolerance_mm'))
            if (not number(target) or not number(actual) or type(tol) not in (float, int)
                    or not 0 <= tol < target or not isinstance(dim.get('datum'), str)
                    or not dim['datum'].strip() or not artifact(dim.get('source'))
                    or dim.get('basis') not in (('measured',) if mode == 'replacement' else ('specified', 'measured'))):
                errors.append(f'{name} needs sourced {field} with matching datum and tolerance')
            elif abs(actual-target) > tol + 1e-9:
                errors.append(f'{name} {field} outside tolerance')
        travel, clearance = row.get('travel_mm'), row.get('available_mm')
        if not number(travel) or not number(clearance) or travel > clearance:
            errors.append(f'{name} needs verified travel within available clearance')
        if row.get('trial') == 'failed' or item.get('result') == 'failed':
            errors.append(f'{name} failed physical trial')
    return errors
