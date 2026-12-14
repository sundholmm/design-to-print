# Designing for a good print

A beginner can describe the object in their own words. The assistant owns the manufacturing decisions. Start with what will be seen, touched, carried, inserted and cleaned. Ask only about missing facts that could change the result. A seam location or infill pattern is usually a decision the assistant can make.

## From brief to design

1. Read the brief and references. Run `dtp_quality` or the offline command below before committing to geometry. Use a short sanitized description on the command line. The assistant interprets the full request, including negations, photos and other languages. English keyword matches are reminders and can be wrong. Add missed topics, dismiss irrelevant ones and preserve explicit requirements.
2. In the private brief identify the viewing direction, priority faces and touch surfaces, hidden regions, must-pass requirements and preferences in order. Separate stated constraints from reversible design choices. Default to function and safety first, then visible finish and ease of use, then waste and time. Respect the user's priorities within feasible choices.
3. For any loaded feature follow the [force and orientation review](mechanics.md) before CAD. Record the loads, find the likely fracture and its local tensile axis, and compare the current pose with a tilt near 45° and a side pose. Run `python3 workflow.py preflight NAME`. The planner's `mechanics` block lists the evidence the gates will ask for. A convenient bed face or a clean slice never offsets tension across layers at a critical root.
4. For each consequential trade-off sketch at least two viable approaches where possible. Record the choice, rejected alternative, reason, uncertainty and test in the job. Retrieve the applicable Bambu guidance. Check the actual material documentation and installed process before choosing numbers. Leave gaps explicit if tools or references are unavailable.
5. Before slicing, compare matched views, measure critical features and identify the intended bed face. After slicing, revisit each decision against the selected plate and digest. Record actual layer numbers, screenshots and warnings. Review `fdm_after_slice`. When a check fails, change one relevant free variable, remeasure and repeat affected checks. Never quietly relax a dimension.
6. Present a short recommendation, the most important compromise and remaining uncertainty in ordinary language. Offer a small representative trial for uncertain appearance, grip or fit. Keep proposed settings, observed paths and physical outcomes separate. The planner and ranking output cannot satisfy a review check by themselves.

## Replacement clips

Before CAD, ask for a side view and an end view of an intact tooth. Mark the flange end, the widest hook section and the point across each section where thickness is taken. Width runs across one tooth. Thickness runs from its inside wall to its outside wall. Axial panel capture is a separate measurement. Record any damage, uncertainty and tolerance. When the original is unavailable, label the proposed geometry as a hypothesis.

Compare those same sections in the exported model and inspect the sliced paths there. Check that the teeth stay separate as they move and that the central opening stays usable at the intended assembly step. If teeth break, [record the failure](mechanics.md#after-a-failure) with observed facts kept apart from possible causes, inspect the fracture location and compare the printed sections separately before changing material. A different material alone does not clear a failed design. Derive the inward travel per side from the opening and the hook span. Room to deflect does not show that the tooth recovers. A previous model can show what changed but cannot establish the original dimensions.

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

For a standalone symmetric rectangular three-pocket tray use [dtp_redesign](redesign.md) with the fixed inputs in mm. It feeds measured widths and the expected footprint into the pocket and bed checks and revises only the divider positions. For other models use [dtp_compare](previews.md) on relevant sections to see component and hole count changes with each offset. Review the image before interpreting a smaller uncovered area. No generic CAD edits are inferred from a section.

## Defect investigation

Identify where the mark appears, which face was on the bed, when it began and what changed. Compare the physical observation with the same region in the actual slice. Check for competing explanations before altering the process. The planner suggests a discriminating check and one trial for stringing, lifting, ringing, roof defects, seams, lost lettering, underside damage, uneven gloss, binding and fractures.

For example, locate the roughness on a lid. Pits matching the infill suggest checking the roof span and top shells. A ridge following perimeter starts calls for seam inspection. Roughness on the underside calls for a support contact comparison. Ironing the top would leave the underside unchanged. Change one variable in a private revision and record the result, including regressions. Use the existing calibration command only for genuine physical measurements. Searchable import and automatic learning remain planned.

## Sources and limits

The planner returns source links with each set of rules. These are engineering starting points and project preferences, reviewed 2026-12-12. Verify applicability and cite the exact edition or snapshot used in a real job. No third-party code or printer settings were imported. See the [audit](audit.md) for the initial revisions.

| Reference | Practice adopted here | Limit |
|---|---|---|
| [Wilson Waters](https://github.com/wilsonwaters/3d-printing) | Explore self-supporting shapes, local reinforcement and splits early | A split needs access, assembly and joint validation |
| [print3d](https://github.com/mfranzon/print3d) | Preserve dimension provenance and distinguish fit purposes | Clearances require relevant measurements |
| [Bambu Studio AI](https://github.com/heyixuan2/bambu-studio-ai) | Consider thin features, bed contact and compatibility before handoff | Some checks still need human inspection |
| [3D printing skill](https://github.com/TrillyD13/3d-printing-skill) | Protect hardware dimensions and record failed attempts | Recheck every interface after resizing |
| [Bambu printer MCP](https://github.com/DMontgomery40/bambu-printer-mcp) | Review fit, flexures, assembly, colour transitions and actual slices in context | Tool availability varies by client |
| [Prusa modeling](https://help.prusa3d.com/article/modeling-with-3d-printing-in-mind_164135), [shells](https://help.prusa3d.com/article/layers-and-perimeters_1748), [seams](https://help.prusa3d.com/article/seam-position_151069), [adaptive layers](https://help.prusa3d.com/article/variable-layer-height-function_1750), [ironing](https://help.prusa3d.com/article/ironing_177488), [variable widths](https://help.prusa3d.com/article/arachne-perimeter-generator_352769) | Relate surface geometry and small features to extrusion paths | General principles only. Confirm Studio controls and printer-specific limits independently |
| [Warping](https://help.prusa3d.com/article/warping_2011), [stringing](https://help.prusa3d.com/article/stringing-and-oozing_1805), [ghosting](https://help.prusa3d.com/article/ghosting_1801) | Form defect hypotheses and isolate changes | A symptom alone cannot establish cause |
