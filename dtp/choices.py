"""Portable handoff prompts. The host owns the question UI and user consent."""
INSTRUCTIONS = (
    "Keep doing authorized work through verification. Never end with just an acknowledgment or promise. "
    "At every decision or handoff, show native choice buttons with the recommended next action first. "
    "Use the host question tool, or a short numbered list if unavailable. Adapt dtp_choices to the job. "
    "For interactive choices, wait indefinitely until the user explicitly answers or dismisses each question. "
    "Never finalize the turn or assume a default while a choice is pending. Resume waiting after timeouts. "
    "Only independent authorized work may continue. Dismissal leaves dependent work on hold. "
    "Before presenting a design choice, flag likely failures during printing, installation and use. "
    "Explain the evidence, mitigation and remaining test. "
    "For any loaded feature, run the force and orientation preflight before CAD. Show the pose table and load diagram "
    "before a design decision. A convenient bed face or clean slice never offsets tension across layers at a critical root. "
    "Geometric clearance never stands in for measured recovery or retention. "
    "Before every measurement request show a matching inline picture with lettered arrows, including on follow-up. "
    "Start with millimetres. Number related groups and use clear views. Continue letters across groups. "
    "Directly below each picture add a Letter / What to measure table explaining every arrow in plain language. "
    "Include both endpoints and exclusions. Acknowledge known sizes separately. "
    "Sketch the actual features or annotate the user's photo. Use a lettered text diagram if images cannot display. "
    "Keep letters stable. End with one copyable text code block for all groups, one blank A = style line per missing letter. Accept ? for unknowns in a single free-text reply. "
    "Map replies to named facts with units and source. Never assume example values. "
    "Never infer permission to print, heat, dry or interrupt from an acknowledgment or default choice."
)

PROMPTS = {
    'brief': ('How should we resolve the open dimensions?',
              'Enter the missing measurements', 'Mark them on a scaled photo', 'Keep a concept study only'),
    'design': ('Which design should we explore next?',
               'Build and verify the recommended concept', 'Compare alternatives', 'Revise the dimensions'),
    'mechanics': ('How should we handle the load and print orientation?',
                  'Compare upright, tilted and side poses', 'Compare a split or separate clip',
                  'Plan an exploratory coupon', 'Record a decorative exemption'),
    'geometry': ('What would you like to check next?',
                 'Slice a separate local copy', 'Compare orientations', 'Review the CAD dimensions'),
    'plate': ('How should we compare these parts?',
              'Check a shared plate with per-object settings', 'Compare separate plates', 'Edit the part list'),
    'conditioning': ('How should we check filament preparation?',
                     'Review all four AMS slots and spool limits', 'Compare drying options', 'Stay with offline design'),
    'review': ('What should we do with the slice findings?',
               'Investigate the unresolved checks', 'Compare a revised slice', 'Save the evidence and pause'),
    'delivery': ('What would you like to do next?',
                 'Review the finished files', 'Start a separate revision', 'Finish here'),
}


def prompt(stage):
    title,*options = PROMPTS[stage]
    return dict(questions=[dict(title=title,options=options)],
                fallback=title+'\n'+'\n'.join(f'{i}. {item}' for i,item in enumerate(options,1)),
                authorization=False)
