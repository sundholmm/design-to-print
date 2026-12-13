# OrcaSlicer native MCP compatibility pilot

**Planned for stable 2.6.0.** Can we replay a plate from OrcaSlicer, explain the actual extrusion paths and show the reviewer the correct layers? Bambu Studio remains the default. The experimental reader has synthetic coverage only. No native session or real Orca export is qualified.

The [upstream merge](https://github.com/OrcaSlicer/OrcaSlicer/pull/17819), [MCP guide](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/main/skills/orcaslicer-mcp-skills/SKILL.md) and [output reference](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/main/skills/orcaslicer-mcp-skills/references/output.md) describe development behavior. Recheck the [release](https://github.com/OrcaSlicer/OrcaSlicer/releases) and the connected build's tool schemas before using these names.

## Offline export screening

Use a fresh private job with the corresponding binary model.stl, NAME.3mf and NAME.gcode.3mf. Set revision, plate 1, sliced_file and sha256 in review.json. Use an already confirmed matching profile. Keep Studio settings intact. Run `python3 -m dtp.orca NAME` or call `dtp_orca_replay` with name. These read-only commands return a pending JSON report and leave the source job untouched.

Only a translated, single-object, single-plate export with matching Bambu-style archive layout, absolute linear XY, relative extrusion, role, width, object labels and layer annotations is a candidate. The [upstream writer](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/libslic3r/GCode.cpp) varies annotations by printer. Unsupported formats stop the check. The reader compares the mesh, settings, slice digest and any supplied inspection receipt. It records producer, version, member, digests and per-layer path counts. A label alone cannot establish identity. Independent Orca preset validation, path coverage and native previews remain open even if the command succeeds.

Run `python3 -m unittest tests.test_orca` for synthetic rejection tests. [Replay prior Studio controls](organizer.md#reproduce-the-checks) with `dtp.case_study` before comparing real exports.

## Before release

- [ ] Select the saved Studio jobs below. For each, record the mesh SHA-256, intended bed face, placement, protected dimensions, Studio build, effective settings, warnings, editable project, exact slice digest and known findings. Mark missing references pending. Reuse existing slices and respect the [Studio launch guard](offline.md).
- [ ] Check the slice and `dividers.json` against the `sha256` and `divider_report` digests in each tray's `review.json`. Record the affected layer numbers and Z heights. Replay the combined plate with `local/preview-env/bin/python -m dtp.mixed NAME --replay`. Exclude jobs with mismatched digests or missing file inventories. Preserve the originals.
- [ ] Start with the project's P2S and 0.4 mm nozzle reference. Record the exact plate, material and process from the reference job. Capture the effective Studio preset values, bed polygon and machine start/end program hashes. Never substitute hardware or overwrite local settings.
- [ ] Run the Studio regression cases below with the preview dependencies installed. Plan separate Orca fixtures for the same checks. Keep real projects, captures and reports under private `jobs/`. Use only synthetic or explicitly selected, sanitized fixtures in Git.

```sh
local/preview-env/bin/python -m unittest tests.test_experiment tests.test_layers tests.test_repair tests.test_offline
```

### Reference cases

| Case | Fixed inputs | What the independent review must establish |
|---|---|---|
| Plain tray | Same verified mesh, orientation, location and process intent | Reopen the editable project and match its geometry and settings to the selected slice. Check first-layer footprint, compensation, layer heights and roof coverage against the intended surfaces. |
| [Thin and recovered dividers](repair.md) | Use the saved baseline, intermediate and corrected meshes as separate revisions. Hold settings fixed. | Check every pocket layer. The Studio intermediate lost paths on just two layers. Locate those in the Studio control. Report the actual gaps or continuous paths in Orca and inspect the corresponding heights. A different result is a finding to explain. |
| [Guide and blade](../README.md#one-plate-different-settings) | Same two meshes, shared material, nozzle, bed and 0.20 mm first layer | Verify placement, clearance and object identity. Check subsequent increments of 0.12 and 0.20 mm respectively, sample three and four walls on layer two and confirm ironing only on the guide. Review seams, shells, infill, support and brim per object. |
| Rejection cases | Separate test copies with wrong preset or nozzle, swapped plate, stale preview, changed archive bytes, missing object labels or unsupported motion | Reject mismatches. Leave ambiguous paths or unavailable evidence pending. No negative case may receive a pass. Include a second plate to catch index errors. |

## On release

1. **Connect.** Record the release tag, exact build, OS, client and available tools. Use an isolated, user-enabled native Orca session. Verify the project and selected plate before each edit batch. Stop on unrelated open work. Keep printer controls, scripts, uploads and persistent preset changes outside the pilot.
2. **Prepare a fresh job per case, platform, revision and plate.** Run `python3 workflow.py init NAME` with a fresh name. Import copies of the reference meshes in a new project. Read back `object_list`, `plate_list` and `settings_get` including effective values and override sources. Compare transforms, sizes and associations. Validate each slicer's settings against its own installed presets, including inherited values, bed polygon and machine programs. Document differences between slicers. A matching name alone cannot qualify a preset.
3. **Slice and export.** Save the editable project separately with `project_save`. Call `plate_slice` for the intended plate and require a successful outcome. Capture warnings, time, filament, support and purge estimates and `plate_slice_stats`. Export `sliced_3mf` via `project_export` to a new `.gcode.3mf`. Hash the exact file with `python3 workflow.py hash PATH`. Map the MCP plate index to the actual archive member and inspector selection explicitly. The development API numbers plates from zero and preview layers from one.
4. **Inspect independently.** Test file-only `inspect_print_file` against the exported archive. Match digest, plate, machine, nozzle and bed. Record unsupported formats. Validate the actual embedded G-code and compare with the table above. Use `view_set` and `window_screenshot` for first layer, critical heights, adjacent layers and roofs. Preview can retain an earlier slice. After any edit, reslice and regenerate all affected evidence. A screenshot or statistics alone cannot establish path continuity.
5. **Replay.** Close the test session after saving its work. Repeat the independent checks from saved bytes without a slicer or printer connection. Repeat on [Windows and macOS](windows.md) using the same immutable exports. Then compare fresh native slices separately. Compare geometry, settings and findings across slicers, allowing documented differences in estimates and toolpath strategy.

## Implementation and decision

Let the client call native Orca MCP directly. Keep SolidCraft responsible for CAD and Python responsible for evidence. Compare the experimental reader against real Orca exports. Identify the producer and version explicitly. Check archive layout, transforms, object labels, feature and width annotations, extrusion modes and arcs before reusing [layer analysis](layers.md). Preserve the existing Studio reader and its tests. Never relabel Orca evidence as Studio output.

For each run, save a private report with relative paths and hashes for the inputs, editable project, slice, selected G-code, inspection, previews and findings. Record expected and observed results, deviations and blockers. Keep unsupported checks pending in `review.json`. Run `python3 workflow.py check NAME` and record gaps. The checker validates bookkeeping. Human review still owns each verdict.

| Decision per build and OS | Minimum evidence |
|---|---|
| Export only | Successful round trip with separate editable and sliced files, confirmed profile, placement and plate. Review remains pending. |
| Single-object review | Export gate plus tray and divider results verified against paths and matching previews, file inspection, repeatable offline replay and all applicable negative tests blocked. |
| Mixed-plate review | Single-object gate plus confirmed overrides and actual per-object paths on the combined plate. Unresolved attribution blocks this tier. |

Record each tier as pass, pending or fail, with the highest supported tier and the first unresolved issue. Repeat affected tests after version changes. Keep Studio for unsupported cases and create a fresh job when switching slicers. No pilot result authorizes printing, changes the default or transfers an approval.
