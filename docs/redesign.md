# Let the organizer revise itself

The assistant can now build a rectangular three-pocket desktop tray, find an undersized opening in the export and move both dividers in a separate revision. The original [round pen holder](../examples/organizer/brief.md) has fixed holes and is left alone. This is a standalone design exercise. The pattern does not establish a fit with real hardware.

## Run locally

Use the preview environment from `./install.sh --previews` and the installed macOS SolidCraft CLI. The live pilot used SolidCraft 0.57.0. Choose a fresh study name for each run.

```sh
local/preview-env/bin/python -m dtp.redesign tray-study
local/preview-env/bin/python -m dtp.redesign tray-conflict --length 115
```

The second command deliberately exits nonzero. Read the report in `jobs/NAME/report.md` and structured evidence in `result.json`. The client bridge exposes `dtp_redesign` with name, length, width, height, wall, floor, side_min and center_min. A client starts with equal openings unless given an explicit seed. The CLI defaults to a deliberately faulty 28 mm seed for the demonstration. Neither entry point opens a GUI document, accepts arbitrary CAD commands, slices or sends files to a printer.

## What changes

The demonstration uses a fixed 120 × 80 × 42 mm envelope, 3 mm walls and 4 mm floor. These are example design inputs. Three minimum clear spans of 35 mm require 117 mm including four walls. The 115 mm conflict case stops before any CAD operation. No automatic change to an input or tolerance is allowed.

| Candidate | Left (mm) | Middle (mm) | Right (mm) | Outcome |
|---|---:|---:|---:|---|
| Initial | 40 | 28 | 40 | Middle short by 7 mm |
| Revised | 36.5 | 35 | 36.5 | All three nominal minima met |

The editable parameters are L, W, H, wall, bottom, middle and the dependent sideGap. The algorithm moves only middle to the nearest feasible value between center_min and L − 4 × wall − 2 × side_min. Keep the two side openings equal. A wider center than this upper bound triggers the opposite correction. Inputs are in mm, 1–500 with up to three decimals. The seed must leave all openings at least 1 mm. Leave room for a reversible 0.5 mm trial in either direction. These are pattern limits, independent of printer capability.

## Independent dividers

By default divider and outside thickness share the wall parameter. Supply `--divider` or the client argument `divider` for an independent internal thickness between 0.1 and 500 mm. The available clear span becomes length minus two outer walls and two dividers. This range describes CAD input only. Use [the sliced correction loop](repair.md) when a divider disappears and the brief permits a wider one.

## What gets verified

1. Preserve a private summary and one fresh job per attempt. Reject existing names. Store inputs, the predicted spans and the previous revision. Rebuild the blank and each cut in isolated headless runs. Check closure, body count, face count, bounding box and stage volume. Derive each CAD span from removed volume divided by the cut cross section.
2. Export editable SolidCraft, STEP and binary STL. Both demonstration candidates displace exactly 99,504 mm³ of material in the solid model. Volume alone cannot distinguish them. Check the STL independently for winding, shell count, normals, bounds and volume. Identify the three horizontal face levels. Intersect the actual triangles between vertex heights to check the intact base and three rectangular openings. Compare all divider, end and front/back widths with the fixed design.
3. Check agreement to 0.0001 mm for geometry and 0.001 mm³ for CAD stage volumes. STL volume tolerance is the greater of 0.001 mm³ and 0.001% of nominal. Numerical agreement is separate from manufacturing tolerance. Change middle on a private copy and restore it from the changed copy. Section both new exports. Preserve matched top, front, right and isometric CAD views when available.
4. Save the quality findings, shortfalls, failed attempts, hashes, decision and measured comparison. The first valid geometry ends the study. Default budget is two attempts, adjustable from one to four with `--attempts`. CLI operations have timeouts. Stop on repeated layouts, no improvement, tool or verification failure. After interruption retain the prior study and rerun under a fresh name.
5. Check each revision with `python3 workflow.py check NAME-r2` or the appropriate suffix. The organizer record binds the revision and evidence hashes. Incomplete views, stale files and rejected layouts remain blockers. This check is expected to report missing manufacturing evidence. No automatic review passes.

Only upright, orthogonal, constant-section pockets are supported. The view is derived from measured rectangles. It is not a slicer preview. These checks do not prove general freedom from self-intersections, STEP equivalence, surface finish, strength or physical fit. Real jobs still need confirmed materials, exact presets, layer review and appropriate trials.
