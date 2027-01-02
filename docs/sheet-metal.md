# Sheet metal parts

Use this path for a part that an online shop cuts from flat sheet and bends. The job keeps the brief, the approach critique, dimensions and fit. It has no slice, print pose, layers or filament.

## Choose the process

Sheet metal suits thin parts with even thickness, flat faces and straight bends that need stiffness, heat resistance or wear resistance. 3D printing suits thick or curved shapes, varying thickness, fast trials and parts that must flex. Compare both in the approach record when either could meet the need.

## Design practice

- Choose the supplier, material and stocked thickness before modeling. They set the bend radius, the smallest flange and the hole distances.
- Use one thickness and, where possible, one bend radius in the whole part.
- Check whether the supplier states an inside or outside radius. Inside radius is outside radius less thickness.
- Keep holes away from bends and edges. Move the hole or lengthen the flange when a distance is too small.
- Say in the brief whether each size is measured inside or outside the bends. Put critical hole patterns on one flat face, because bending is less accurate than cutting. Use a slot where a pattern crosses a bend.
- Never invent a K-factor. Ask the supplier, or treat the flat pattern as reference and order from the 3D model.
- Test an uncertain fit with a full-scale paper, cardboard or printed template before ordering.
- Assess strength and stiffness separately. The checker does not.

## Steps

1. Run `python3 workflow.py init NAME --type sheet_metal`. This sets `job_type` in review.json. A review without that field is a 3D print.
2. Fill in the brief and the function and approach record. Run `python3 workflow.py preflight NAME`. Poses and layer directions are not needed.
3. Read the SolidCraft skill `solidcraft-sheetmetal`, set the sheet rule to the supplier's radius and model the part.
4. Save the replies of `sheet.flat_pattern`, `sheet.export_bend_table` with format json, `inspect.holes` and `sheet.measure_body` in the job. The results file of a headless build that runs these commands works too.
5. Run `python3 -m dtp sheet record NAME FILE... --supplier SUPPLIER --material MATERIAL`, or `dtp_sheet`. It writes sheet-check.json and binds the files to the review. `python3 -m dtp sheet check FILE...` with the same options checks files without a job.
6. Fix the findings in the model and measure again. Run `python3 workflow.py design NAME`.
7. Export the STEP file. Record it as `step_file` with its `sha256`, complete the checks in review.json and run `python3 workflow.py check NAME`.

The checks to complete are dimensions, reference, fit, manufacturing and export. For export, compare the STEP file with the model.

## Results

| Result | Meaning |
|---|---|
| pass | Every measured feature meets the limit under each reading of it, or the part has no such feature |
| fail | At least one feature misses the limit under every reading |
| unknown | A measurement is missing, the supplier lists no value, or the result depends on where the supplier measures from |

Some suppliers do not say where a flange or hole distance starts. The checker then measures both from the bend tangent and from the sharp outer corner. The two must agree for a pass or a fail.

A fail or unknown holds the job. The supplier's official limits must be obeyed, so a failed one always needs a design change. The other findings can be accepted in review.json under `sheet.accepted` by rule id. Setting advice aside needs a `reason`. An official rule with an unknown result also needs `evidence`, a file in the job with the supplier's answer. An accepted finding is shown as accepted, never as a pass. New measurements clear earlier acceptances.

The checker does not cover strength, open notches beside a bend, tool access in closed shapes or whether the STEP file matches the measurements. It reports features such as countersinks, pockets and rolled panels as unknown.

## Supplier profiles

Each file in `dtp/suppliers/` describes one supplier. Code and instructions hold no supplier numbers. Every limit has an `id`, a `measure`, a `test`, its value and these fields.

| Field | Content |
|---|---|
| `status` | `official` for the supplier's specification, `blog` for its advice articles, `derived` for a value calculated from another |
| `source` | URL of the page or image that states it |
| `read` | Date it was read |
| `note` | How an unclear statement was interpreted, and anything that is our own choice |

The value is a fixed `value`, a `thickness_factor`, a `by_thickness` table or a list of `values`. With both a value and a factor the stricter one applies. A thickness missing from a table gives unknown. To add a supplier, add a file. Read the pages again before an order, because limits change, and look inside images as well as text.
