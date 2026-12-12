"""Check SolidCraft summary snapshots around a reversible parameter trial."""
from math import isfinite


def bodies(snapshot):
    rows = snapshot['bodies']
    if not rows or len(rows) != snapshot['body_count']:
        raise ValueError('Missing bodies or inconsistent body count')
    result = {}
    for row in rows:
        name = row['name']
        if not isinstance(name, str) or not name.strip() or name in result:
            raise ValueError('Each body needs a distinct name')
        if type(row['faces']) is not int or row['faces'] <= 0:
            raise ValueError(f'Invalid face count: {name}')
        low, high = row['bbox']['min'], row['bbox']['max']
        volume = row['volume_mm3']
        if (row['closed'] is not True or len(low) != 3 or len(high) != 3
                or not all(type(v) in (float, int) and isfinite(v) for v in (*low, *high, volume))
                or volume <= 0 or any(a >= b for a, b in zip(low, high))):
            raise ValueError(f'Invalid or open solid: {name}')
        result[name] = row
    return result


def compare(data, name, axis, nominal, varied, tolerance):
    if not all(isfinite(v) and v > 0 for v in [nominal, varied]) or not isfinite(tolerance) or tolerance < 0:
        raise ValueError('Invalid expected extents or tolerance')
    if abs(nominal - varied) <= 2 * tolerance:
        raise ValueError('Expected intervals must be distinct')
    try:
        before = bodies(data['before'])
        trial = bodies(data['trial']['measure'])
        after = bodies(data['after'])
        if data['trial']['errors'] != []:
            raise ValueError('Parameter rebuild reported errors')
        if before.keys() != trial.keys() or name not in before:
            raise ValueError('Expected the same named bodies through the trial')
        for body, baseline in before.items():
            previous, current = baseline['faces'], trial[body]['faces']
            if previous != current:
                raise ValueError(f'Face count changed for {body}: {previous} to {current}')
        if before != after:
            raise ValueError('Restored body summaries differ from baseline')
    except (TypeError, KeyError) as exc:
        raise ValueError('Invalid SolidCraft summary structure') from exc
    idx = 'xyz'.index(axis)
    values = []
    for snapshot, expected in ((before, nominal), (trial, varied), (after, nominal)):
        box = snapshot[name]['bbox']
        actual = box['max'][idx] - box['min'][idx]
        if abs(actual - expected) > tolerance:
            raise ValueError(f'Expected {expected} mm, observed {actual} mm')
        values.append(actual)
    return dict(body=name, body_count=len(before), axis=axis, observed_mm=values,
                expected_mm=[nominal, varied, nominal], tolerance_mm=tolerance,
                face_counts={k: v['faces'] for k, v in before.items()},
                restored_summaries_equal=True)
