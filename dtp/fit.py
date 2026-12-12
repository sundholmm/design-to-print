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
    errors = []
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
