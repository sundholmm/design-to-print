# Removable divider clearance trial

The fixed organizer maximizes clear width. Removable dividers make cleaning and rearrangement easier, but guides take space. Test one joint before committing to a full assembly. This demonstration uses gravity seating and lateral guidance. It cannot retain a divider when inverted.

## Build the two references

Run these commands in the preview environment with SolidCraft and Bambu Studio installed. Use fresh names.

```sh
local/preview-env/bin/python -m dtp.slot sample
```

This creates separate jobs for sample-blade and sample-guide. Each has editable CAD, STEP, a checked STL, a parameter trial and a coupon fit plan. The 16 × 12 × 2 mm blade prints flat. The 20 × 12 × 12 mm guide prints with its 2 mm floor down. A straight slot runs through the full 12 mm depth. The starting slot deliberately has zero clearance. Keep this reference for measurement only.

Prepare each job's trusted NAME.3mf and NAME.gcode.3mf as in the [tray study](repair.md). Use one translated object on plate 1, identical confirmed system settings, linear extrusion, no supports and constant 0.20 mm layers. Inspect both slices. Keep the receipt and matching digest in each job. The next command runs Studio locally on copies of the guide.

```sh
local/preview-env/bin/python -m dtp.slot trial --correct sample
```

## Read the result

The loop checks the blade's ten layers, the guide floor and all fifty engagement layers. At each height it measures the tighter side of a centred 2 mm blade against the buffered extrusion paths. It checks continuous face coverage along the central 11 mm. First-layer orientation screening allows a 0.15 mm buffer inside a 0.5 mm perimeter margin. The separate layer review still reports footprint differences.

A baseline deviation over 0.05 mm stops correction. Otherwise the loop subtracts the measured bias from each trial clearance, rebuilds and re-slices three guides. The minimum per-side gap must track its target within 0.005 mm computationally. This numerical check says nothing about printer accuracy. The report in jobs/trial/result.json records the projects, slice hashes, layer measurements and middle trial. Check each revision's Studio warnings, actual paths and first layer separately.

| Job suffix | Target per side | Nominal slot at zero bias |
|---|---:|---:|
| r1 | 0.05 mm | 2.10 mm |
| r2 | 0.10 mm | 2.20 mm |
| r3 | 0.15 mm | 2.30 mm |

Earlier versions tried 0.10, 0.20 and 0.30 mm. In the first physical trial only the tightest of those came close to holding, so the range now starts nearer contact and moves in 0.05 mm steps.

## Plan the physical plate

The separate slices above are digital measurements. Reuse any existing blade. Print the guides you want to compare together, so the printer runs its startup and calibration once.

```sh
local/preview-env/bin/python -m dtp.slot trial-plate --plate trial-r1 trial-r2 trial-r3
```

The command takes two to six reviewed guide jobs with identical settings and distinct clearances. It checks each single slice again, places the guides in one row centred on the bed with the widest slot on the left, saves an editable project and slices it. On the combined slice every guide must sit at its planned position, belong to one object, keep its clearance on all fifty engagement layers and match the paths of its own single slice. Extrusion outside the planned guides stops the command. The report in jobs/trial-plate/plate.json lists positions, clearances and the time for the shared plate against separate prints.

The plate is a new job with its own digest and review. Earlier approvals of single guides do not carry over. The guides look identical, so mark each one as it comes off the bed. Keep the zero-clearance reference digital unless explicitly chosen for a trial.

## Physical decision

One recorded trial, by feel only: a 2 mm PLA blade printed flat, guides printed upright with a 0.4 mm nozzle and 0.20 mm layers. The blade fell out at 0.20 mm per side, was loose at 0.10 mm, held through ten insertions at 0.05 mm and would not enter at zero. Two tighter guides on a shared plate took about 18 minutes against about 32 minutes separately. Treat this as one sample for one printer and material, not a general fit rule.

Keep each guide in a labelled container. Record measured blade thickness and slot width, then seat the blade on its 12 mm edge through 10 mm of travel. Compare free play, binding, wear, surface marks and pull force over ten cycles. Check the touch edges and front seam under the same lighting. Record failures as well as successes. Do not select an assembly fit until the required retention, alignment and thickness allowances have been measured. A different material, orientation, load or interface needs its own review.
