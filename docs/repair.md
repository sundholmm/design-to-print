# Correcting a missing tray divider

A CAD divider may be absent from the paths a slicer commands. For a standalone three-pocket tray the assistant can check the slice, widen both dividers symmetrically within a declared limit and compare a new slice with the original. The result is a path finding. Printed strength, finish, clearance and dispatch remain separate decisions.

## Start with a trusted source

1. Use a verified [tray revision](redesign.md), such as the selected job from a [design study](studies.md). A wall chosen by the strategy has a separate internal divider parameter. A user-specified wall stays fixed. Supply an independent divider to the tray builder only if the design allows it.
2. Keep the revision's native model, mesh, measurements, requirements and review intact. Save a trusted unsliced Bambu Studio project as `jobs/SOURCE/SOURCE.3mf` with that exact model.stl. Use a single unpainted part on plate 1 in the original orientation, with translation only. Use a confirmed local profile, installed BBL system presets, one filament, supports off, constant layer height, numeric outer wall width in mm, linear moves and relative extrusion. Additional features.json constraints require manual registration.
3. For an existing slice use `SOURCE.gcode.3mf` and record its filename, plate 1 and exact SHA-256 in review.json. The loop reuses its bytes, checks any saved inspection receipt and copies Studio result.json when available. A failed result or wrong plate stops the study before correction. Warnings remain visible and missing diagnostics need manual review. New divider reports bind the Studio result digest. Without a slice it invokes Studio locally on a copy. A stale declared slice blocks the run.
4. Set the largest acceptable divider thickness from the brief. Omit the limit for inspection only. A fixed wall, missing evidence or an infeasible constraint stops automatic redesign.

For example, the following commands describe a deliberately thin test piece. The first builds the geometry. Complete the Studio project step before the second command. The sample numbers are regression inputs, not recommended manufacturing settings.

```sh
local/preview-env/bin/python -m dtp.redesign thin --seed 35 --divider 0.2
local/preview-env/bin/python -m dtp.repair correction thin-r1 --max-divider 0.8 --attempts 2
```

The client tool `dtp_repair` accepts name, source, max_divider and attempts. Restart the client after updating the bridge. The default budget of two includes the baseline. The maximum is four. Each revision has its own job. Nothing is sent to the printer.

## Decision and evidence

- Match the editable and sliced mesh, translation, settings, selected plate, key G-code annotations and layer stack. Check that estimated first-layer coverage includes the interior of the solid bed face and stays within one nominal outer line width of the exterior.
- Recover the pockets from the STL. For each layer with its midpoint above the floor, project extruding model centrelines along each wall. Exclude one outer line width near each junction. Record gaps over 0.05 mm, affected layers and source lines. Missing exterior walls, supports or centrelines intruding into protected pocket regions block correction.
- For a missing divider, try at least one nominal outer line width or half a line width more than the current thickness, whichever is larger. Clamp to the allowed maximum and available space on each side. The exterior, floor and centre opening stay fixed. Preserve both side minima. No process settings change.
- Rebuild from named parameters, run the reversible trial and remeasure the mesh. Replace the mesh in a copy of the project and re-slice. Require a strict reduction in the set of missing layer and divider pairs with no new failures. Stop on recovery, no improvement, missing clearance, mismatched evidence or budget exhaustion.
- Read `jobs/NAME/report.md` and `result.json` for the decision, hashes, warnings and matched previews. Each measured revision binds dividers.json and a [layer report](layers.md) in review.json. Inspect the selected archive with inspect_print_file and refresh layer evidence after adding inspection.json. Review the actual toolpaths, seams, support access and any Studio diagnostics. Treat inherited project thumbnails as stale. Only the reviewer can pass checks.

Projection does not establish a continuous bonded wall or detect every local flaw. Disconnected segments can overlap in projection. Tests exercise native CAD when available and synthetic Studio-style archives, including missing and restored paths. A real matched Studio trial also reproduced the loss and recovery. Intermediate paths were missing on only two layers, so a single preview would have missed the defect. First-layer compensation and slicer diagnostics still need independent review.

Both correction commands compare the bed polygon and start and end programs against the installed machine preset, including inherited templates. A project can carry the right name and still contain generic defaults. Resolve such conflicts in the editable project before proceeding.

## Optional bottom fill trial

Pass `--retry-fill` or MCP `retry_fill: true` only when the bottom pattern may change. After a protected first-layer coverage failure the workflow checks the residual area against planned rectangular compensation. A monotonic baseline with missing material and no significant excess can trigger one separate concentric fill trial. The trial uses its own job and digest. Its baseline record retains the failed source and gap evidence. Further divider attempts keep the revised pattern fixed. Inspect bottom appearance, adhesion and Studio warnings on the selected plate.
