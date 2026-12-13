"""Combine stated design constraints with conservative English feature recognition."""
import re

FIELDS = ('required', 'prohibited', 'interfaces', 'freedoms')
FEATURES = {'tray-v1': {'three_pockets', 'fixed_dividers'}, 'cup-v1': {'open_top'}}
DIVIDER = r'(?:dividers?|partitions?|separators?)'
MOVABLE = r'(?:removable|adjustable|sliding|detachable|lift[ -]out|take[ -]out|moveable|movable)'


def merge(*records):
    result = {field: [] for field in FIELDS}
    for record in records:
        if record is None:
            continue
        if not isinstance(record,dict) or set(record)-set(FIELDS):
            raise ValueError('Expected required, prohibited, interfaces or freedoms in intent')
        for field,items in record.items():
            if not isinstance(items,list) or not all(isinstance(s,str) and s.strip() for s in items):
                raise ValueError('Intent entries must be lists of nonempty feature names')
            for item in items:
                value = re.sub(r'[ -]+','_',item.strip().lower())
                if value not in result[field]:
                    result[field].append(value)
    return result


def extract(text, supplied=None):
    text = text.replace('’',"'")
    result = merge(supplied)
    for clause in re.split(r'[.;,\n]|\bbut\b',text):
        if not re.search(rf'\b{DIVIDER}\b',clause):
            continue
        neg = r"(?:no|without|avoid|never|not|don't want|do not want)"
        if re.search(rf"\b{neg} (?:any )?(?:fixed|permanent|built[ -]in) {DIVIDER}\b",clause):
            result['prohibited'].append('fixed_dividers')
        if re.search(rf'\b{neg} (?:any )?{DIVIDER}\b',clause):
            result['prohibited'].extend(['fixed_dividers','removable_dividers'])
        if re.search(rf'\b{neg} (?:any )?{MOVABLE} {DIVIDER}\b',clause):
            result['prohibited'].append('removable_dividers')
            continue
        if any(re.search(pattern,clause) for pattern in (
            rf'\b{MOVABLE} {DIVIDER}\b',
            rf'\b{DIVIDER}\b.*?\b(?:{MOVABLE}|removed|lift out|come out|take out|adjusted|repositioned)\b',
            rf'\b(?:remove|take out|lift out|reposition) (?:both |the |these )?{DIVIDER}\b',
            rf'\btake (?:the )?{DIVIDER} out\b',
        )):
            optional = re.search(rf'\boptional {MOVABLE} {DIVIDER}\b|'
                                 rf'\b{MOVABLE} {DIVIDER} (?:are )?optional\b',clause)
            result['freedoms' if optional else 'required'].append('removable_dividers')
        elif re.search(rf'\bfixed {DIVIDER}\b',clause) and 'fixed_dividers' not in result['prohibited']:
            result['required'].append('fixed_dividers')
    return merge(result)


def blockers(intent, pattern, shape=None):
    offered = FEATURES[pattern] | ({shape} if shape else set())
    known = set.union(*FEATURES.values()) | {'removable_dividers','round','square'}
    issues = []
    if intent['interfaces']:
        issues.append('Measure interfaces and plan a coupon for '+', '.join(intent['interfaces']))
    for item in intent['required']:
        if item not in offered:
            issues.append('Define retention and clearances for a removable divider trial.'
                          if item=='removable_dividers' else 'Pattern cannot provide '+item)
    for item in intent['prohibited']:
        if item in offered or item not in known:
            issues.append('Check excluded feature before modeling: '+item)
    return issues
