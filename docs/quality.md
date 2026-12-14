# Designing for a good print

A beginner can describe the object in their own words. The assistant owns the manufacturing decisions. Start with what will be seen, touched, carried, inserted and cleaned. Ask only about missing facts that could change the result. A seam location or infill pattern is usually a decision the assistant can make.

## From brief to design

1. Read the brief and references. Run `dtp_quality` or the offline command below before committing to geometry. Use a short sanitized description on the command line. The assistant interprets the full request, including negations, photos and other languages. English keyword matches are reminders and can be wrong. Add missed topics, dismiss irrelevant ones and preserve explicit requirements.
2. In the private brief identify the viewing direction, priority faces and touch surfaces, hidden regions, must-pass requirements and preferences in order. Separate stated constraints from reversible design choices. Default to function and safety first, then visible finish and ease of use, then waste and time. Respect the user's priorities within feasible choices.
3. For any loaded feature follow the [force and orientation review](mechanics.md) before CAD. Question the approach first and answer the objections to it. Record the loads, find the likely fracture and its local tensile axis, and compare the current pose with a tilt near 45° and a side pose. Run `python3 workflow.py preflight NAME`. The planner's `mechanics` block lists the evidence the gates will ask for. A convenient bed face or a clean slice never offsets tension across layers at a critical root. Apply the [engineering lessons](lessons.md) on roles, whole motion, clean surfaces and matching the test to the claim.
4. For each consequential trade-off sketch at least two viable approaches where possible. Record the choice, rejected alternative, reason, uncertainty and test in the job. Retrieve the applicable Bambu guidance. Check the actual material documentation and installed process before choosing numbers. Leave gaps explicit if tools or references are unavailable.
5. Before slicing, compare matched views, measure critical features and identify the intended bed face. After slicing, revisit each decision against the selected plate and digest. Record actual layer numbers, screenshots and warnings. Review `fdm_after_slice`. When a check fails, change one relevant free variable, remeasure and repeat affected checks. Never quietly relax a dimension.
6. Present a short recommendation, the most important compromise and remaining uncertainty in ordinary language. Offer a small representative trial for uncertain appearance, grip or fit. Keep proposed settings, observed paths and physical outcomes separate. The planner and ranking output cannot satisfy a review check by themselves.

## Replacing a snap part

Before CAD, ask for a side view and an end view of an intact tooth. Mark the flange end, the widest hook section and the point across each section where thickness is taken. Width runs across one tooth. Thickness runs from its inside wall to its outside wall. Axial panel capture is a separate measurement. Record any damage, uncertainty and tolerance. When the original is unavailable, label the proposed geometry as a hypothesis.

Compare those same sections in the exported model and inspect the sliced paths there. A previous model can show what changed but cannot establish the original dimensions. For travel, recovery and what to do after a break see the [force and orientation review](mechanics.md#after-a-failure).

## Try it offline

```sh
python3 -m dtp quality "A desk organizer with three pockets and raised lettering"
python3 -m dtp quality "A matte headphone stand" --topic curves
python3 -m dtp quality "The lid has stringing and a rough top"
python3 -m dtp rank docs/quality-example.json
```

The same operations are available through the local client bridge as `dtp_quality` and `dtp_rank`. No additional packages, printer access or file writes are needed. Save decisions with the private job. Topic hints include pockets, flat, curves, load, stand, fit, flex, detail and colour.

### Example conversation

> Make a tidy three-pocket organizer for the front of my desk. I want a small label on it.

Ask what must fit and how much space is available if still unknown. Treat the front and rim as visible. Suggest an upright body with open pockets, a continuous rim and aligned dividers. Try the seam at a rear corner. Compare an integrated label with a separate face insert if the lettering is difficult to resolve. The insert introduces a new interface and assembly step. Keep that option pending until the fit is established.

Inspect the bottom footprint, first pocket floors, divider paths, actual seam starts and the smallest enclosed letter. Compare details using [mesh previews](previews.md) before proposing edits. A good render cannot establish readability, gloss or how the rim feels. For a demanding finish, use a small corner with the actual rim and label at full size in the proposed orientation.

### Comparing alternatives

[Worked input](quality-example.json) is fictional. In this example the quickest layout blocks an opening. The upright layout beats the side layout because avoiding contacts on the front comes before time. Reversing the preferences changes the winner among the feasible options only.

- Declare common `required` checks and ordered `priorities` before scoring. Include every hard constraint relevant to this decision. Use one unit and method per metric across all candidates. Compare the same revision scope and process conditions, or document the intentional variable.
- For each candidate give a unique `name`, `checks` and `metrics`. Each observation contains `value` and a nonempty `evidence` reference. Only explicit `pass` satisfies a check. Use `fail` or `pending` otherwise. A missing observation excludes that option from preference. Metrics are finite nonnegative penalties, lower is better. Use meaningful measurement precision and preserve ties.
- The first differing metric decides. No weighted score can offset a failed check. An empty preferred list means obtain evidence or revise. A single eligible option still needs review. The comparator trusts the reviewer to check the sources, units, revision, digest and scope. It cannot inspect images or verify references. Keep the inputs with the report.

## Checking the model

Use [dtp_compare](previews.md) on relevant sections to see component and hole count changes with each offset. Review the image before interpreting a smaller uncovered area. No generic CAD edits are inferred from a section.

## Defect investigation

Identify where the mark appears, which face was on the bed, when it began and what changed. Compare the physical observation with the same region in the actual slice. Check for competing explanations before altering the process. The planner suggests a discriminating check and one trial for stringing, lifting, ringing, roof defects, seams, lost lettering, underside damage, uneven gloss, binding and fractures.

For example, locate the roughness on a lid. Pits matching the infill suggest checking the roof span and top shells. A ridge following perimeter starts calls for seam inspection. Roughness on the underside calls for a support contact comparison. Ironing the top would leave the underside unchanged. Change one variable in a private revision and record the result, including regressions. Record only genuine physical measurements with the calibration command.

## Sources

The planner returns source links with each set of rules. They are starting points. Check that a source applies to the actual material, printer and slicer before relying on a number.
