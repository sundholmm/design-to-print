# Engineering verification plan for capabilities 1–8

Planning baseline, 12 December 2026. These checks support the [autonomous design plan](autonomous-design.md). The [roadmap](../ROADMAP.md) sets the combined delivery order. The [engineering procedure](engineering-v1.md) still governs reviews.

## Verification dependencies

**First toolpath demonstration.** Give a reviewer a sliced asymmetric part. They select a plate and layer, see where the printer is commanded to extrude, and identify a reversed bed face. Swapping the archive or selecting another plate must invalidate that view. Use a synthetic two-plate fixture in CI and a separately reviewed Studio slice for the real demonstration.

| Work | Start when | Deliver to the reviewer |
|---|---|---|
| 1 · High | Immediately, using the existing parser | Selected-layer image, first-layer comparison and source lines |
| 2 · High | Alongside 1, using saved settings first | Per-field differences and a reproducible job profile |
| 3 · High | Independently of Studio | Intersecting face pairs with locations |
| 4 · High | 3 can identify trustworthy regions | Thickness map in mm. Add line-width and path comparisons after 2 and 1 |
| 5 · Medium | Reuse the bed transform and sections from 1 and 4 | Unsupported regions, candidate spans and actual support paths |
| 6 · Medium | Use 2 and 3 for reproducible coupon jobs | Parametric 1:1 test pieces. Review both bodies with 1 or separate Studio evidence |
| 7 · Medium | Independent of slicing. Can run alongside 5 and 6 | Aligned photo, CAD outline and residuals with uncertainty |
| 8 · Medium | Use 2 for matching. Use 6 for the first physical feedback trial | Opt-in session log and a summary of comparable measurements |

## Shared review rules

- Keep one revision and plate per private job. Write each analysis to a fresh subdirectory with a JSON report, relative image paths and a human-readable summary. Include the method version, input hashes, units, parameters, tolerances, coverage and unresolved cases. Reuse the existing preview environment for images. Keep core setup and checks usable offline.
- Record only relevant inputs. Mesh analyses depend on the exact STL, orientation-dependent analyses also need the transform, and sliced views need the archive SHA-256, selected member, plate, Studio version and process snapshot. Photo results depend on the original image, landmarks and CAD view. Preserve older reports when an input changes.
- Keep schema 2. Link one summary per existing review check and let it reference its supporting reports. Extend `workflow.py check` to validate referenced files and input identities for newly declared reports. Preserve legacy behavior for older jobs. Test a changed input, missing image and mismatched revision. A stale report cannot satisfy its check.
- Label geometric estimates, commanded paths, live observations and physical measurements separately. Missing coverage remains pending with a reason. A confirmed contradiction is a finding for review. Only a reviewer sets a check to pass. No analysis, profile update or monitoring action grants dispatch permission.

## 1. Actual G-code visualization

**Starting point.** `dtp/toolpaths.py` parses a limited Studio dialect. `dtp/experiment.py` draws symbolic first, middle and top paths for constant-section comparisons. `dtp/studio.py` checks plate 1 and translated single-body geometry. Keep those experiment constraints local to the experiment.

1. Extract a reusable selected-member reader from `dtp/slice.py`. Enforce its size, line and duplicate checks. Map one-based plate N to `Metadata/plate_N.gcode` and MCP index N−1. Match the archive digest, plate, model and nozzle against the `inspect_print_file` receipt. Allow clearly marked offline exploration with inspection pending.
2. Provide arbitrary layer selection without probe coordinates. Start with absolute XY and relative E. Preserve source line, layer Z, object, role, tool and annotated width. Separate travel, retraction, priming and model extrusion. Flag unsupported modes, arcs and unknown deposition explicitly. Never silently omit them from a complete view.
3. Render a common-scale plan view with a legend, layer selector, role filters and exportable PNGs. Show centrelines by default and optional estimated footprints from width annotations. Compare first-layer model paths to the expected bed face in bed coordinates. Use an asymmetric recess or datum to detect reversal. Separate brim, support and purge from the model. Record ambiguous symmetry and declared compensation.
4. Extend coverage to support interfaces, bridges, roofs, small features, seam starts, tool changes and multiple objects. Add arc support only with verified interpolation and endpoint tests. Keep Studio Preview captures alongside the report for manual cross-checks.

**Acceptance.** On plate 2 of a two-plate fixture, match known segment endpoints, roles, widths and layer counts. A travel-only move adds no deposited area. A reversed asymmetric part produces a localized difference. Wrong receipts, truncated layers and unsupported moves keep toolpath review incomplete. Cross-check selected layers against Studio Preview, including a support inside a pocket. Record warnings, estimated time and mass alongside the images.

## 2. Automatic printer profile synchronization

**Starting point.** `dtp/local.py` defines six profile fields. `dtp/onboard.py` collects them manually. Studio validation currently adds experiment-specific constraints such as uniform widths.

1. Separate general matching from experiment rules. Compare printer, machine preset, nozzle, plate, filament preset and process preset across the saved profile, installed presets, editable project and slice. Capture effective overrides and versions. Use Studio or `get_slice_settings` for resolved settings. Report unresolved inheritance and ambiguous custom presets.
2. At setup and before slicing, automatically refresh available local sources. Through the user's authorized client, optionally add timestamped observations from `get_printer_status` and `get_printer_filaments`. Record slot mapping separately. A loaded material type cannot establish a precise filament preset. Confirm the physical plate when it cannot be observed.
3. Show each value, source, age and conflict. Automatically refresh a private candidate snapshot. Apply changes to the saved profile only after confirmation, with an atomic write, backup and preservation of unrelated fields. Never substitute a machine or silently change an existing job. Freeze confirmed settings per job and compare them again after slicing. Keep live readiness separate from offline slicing.

**Acceptance.** Replay exact matches, a changed nozzle, a removed preset, conflicting project overrides, ambiguous AMS slots and an offline printer. A second identical sync leaves the profile unchanged. Declining a change preserves the original bytes. Missing required presets block slicing. Stale live data cannot confirm readiness. Reports contain no connection details or raw status payloads.

## 3. Mesh self-intersection detection

**Starting point.** `dtp/mesh.py` checks exact shared edges, winding, normals, shells, extents and signed volume. A closed mesh can still cross itself.

1. Retain stable triangle indices. Use a bounding-box hierarchy to narrow candidate pairs, then test triangle intersections with robust orientation predicates and a coplanar overlap test. Exclude only the shared vertex or edge allowed by adjacency. Check adjacent faces for overlap beyond that boundary.
2. Distinguish crossings, duplicate faces, coplanar overlap, non-adjacent touching and numerically uncertain pairs. Output counts, affected face IDs, coordinates and highlighted views. Record precision and any work limit. Leave incomplete scans pending. Keep the source mesh unchanged.
3. Integrate with the mesh report. Flag signed volume as unreliable on self-crossing geometry. Benchmark candidate counts, memory and elapsed time on the bundled examples and a dense synthetic part before choosing an optional geometry dependency.

**Acceptance.** Detect a self-crossing closed shell that passes edge pairing, overlapping adjacent faces and a reversed duplicate. Clean triangulated planes, a cube and narrowly separated faces must produce no false crossings. Compare small fixtures against exhaustive pair checks. A forced early stop must report incomplete coverage.

## 4. Minimum wall thickness visualization

**Starting point.** The [section preview](previews.md) estimates line coverage at one height. Wall thickness needs a distance through material and a record of where that distance was sampled.

1. On a validated mesh, sample inward from faces and refine near thin regions, edges and sharp changes. Find the first opposing material boundary using the spatial index from 3. Reject ambiguous grazing hits and rays crossing empty gaps. Cross-check troublesome areas with sections.
2. Produce a color scale in mm, section views, minimum **sampled** thickness, coordinates, area below a specified threshold, sample spacing and a distinct unknown mask. Rerun at finer spacing and report how the minimum changes. Avoid claims of a global minimum or mechanical strength.
3. Keep the design minimum separate from process warnings. Compare the map to effective extrusion widths from 2 and corresponding deposited paths from 1. Where no requirement is specified, show measurements without a pass threshold.

**Acceptance.** Use known parallel walls, a curved shell, taper, separated ribs and the nine [detail fins](../examples/detail/brief.md). For flat fin interiors target ±0.02 mm on the synthetic fixture, with the thinnest 0.20 mm fin located correctly. Declare separate tolerances for curved fixtures from tessellation and sampling. Changing line width changes process warnings while measured geometric thickness stays fixed.

## 5. Overhang and bridge heatmaps

1. Transform each body into its verified print orientation. Color downward faces by angle from vertical, with a vertical wall at 0° and a horizontal underside at 90°. Exclude bed contact. Show the selected warning angle and its source. Use a continuous scale if no process limit is known.
2. Compare consecutive sections at the actual layer heights. Use the specified overlap allowance to find unsupported material. Separate newly floating islands, single-sided overhangs and spans with plausible anchors at both ends. Report candidate direction, unsupported length in mm, anchor overlap and layer range. Flag uncertain directions.
3. Use the paths from 1 to check actual bridge direction, support interfaces and where extrusion starts. Highlight discrepancies, internal pocket contacts and potential removal problems. Display the geometry prediction and the sliced result side by side. Keep material-specific span limits unset until supported by measurements.

**Acceptance.** Test an angle ramp, flat bed face, cantilever, floating island and two-post bridge with a known gap. Rotating the fixture must move the risk regions. Adding sliced support must change the path comparison while preserving the original geometric map. A one-ended span cannot be counted as an anchored bridge.

## 6. Automatic fit coupon generation

**Starting point.** Generalize the [pin and bore example](../examples/coupon/brief.md), `dtp/demo.py` rebuild stages and `dtp/fit.py` checks. Begin with cylindrical clearance fits. Add slots and tabs after that workflow passes.

1. Read an interface specification with shared parameter names, nominal dimensions, uncertainty, fit purpose, tolerances, engagement depth, approach, orientation, surface finish and process. Require a supported nominal or explicit test range. Ask for missing critical inputs if a faithful test cannot be defined. Keep the assembly pending.
2. Generate a fresh schema 2 coupon job at scale 1. Vary one named dimension across labeled offsets. State radial versus diametral gaps. Check spacing, remaining walls and label legibility. Keep labels off mating faces. Preserve the relevant root, lead-in and insertion path. Reject geometry the template cannot reproduce.
3. Generate editable SolidCraft inputs and an option table offline. With SolidCraft available, verify the working copy before edits, rebuild, measure each variant, vary and restore parameters, and export native CAD, STEP and per-body STL. Verify bed orientation, spacing and the intended process in the slice.
4. Record measured dimensions, insertion effort and failed options separately for each label. Link the matching physical record to an assembly only after review. Reassess after changes to geometry, orientation, material or process.

**Acceptance.** Reproduce the 6 mm pin and 6.2, 6.4 and 6.6 mm bores with radial gaps of 0.1, 0.2 and 0.3 mm. Changing the shared pin diameter must preserve those gaps. Reject mixed offset conventions, overlapping options and a scaled coupon. Generating or slicing a coupon alone must leave assembly fit unresolved.

## 7. Photo-to-CAD comparison overlays

1. Start with a straight-on image, a reference in the feature plane, visible landmarks and a matching CAD projection. Save crop, orientation, scale source, landmark uncertainty and excluded areas. Preserve the original image inside the job.
2. Use SolidCraft `compare_picture` for the exterior silhouette. It fills holes, so compare bores, centers and other internal features separately using explicit landmarks or traced contours. Align by a rigid transform and uniform scale. Permit planar perspective correction only with sufficient known coplanar references in two directions. Reserve independent check points.
3. Export a common-scale overlay, difference mask and residual table. Show signed offsets in pixels and, when supported, mm with uncertainty. Report occlusion, lens distortion and out-of-plane features. Keep unscaled views qualitative. Never use a fitted dimension to validate itself or automatically update CAD.

**Acceptance.** Recover a known planar transform on a synthetic image within one pixel at held-out points. Detect a shifted hole with an unchanged silhouette. A missing scale, poor alignment or an obscured feature must suppress unsupported dimensional claims. Compare one manually marked reference with the overlay before enabling quantitative reports.

## 8. Print monitoring and calibration feedback

**Starting point.** `dtp/local.py` records nominal and measured values with the active profile at entry time. Future observations need the process that produced the part, even if the current profile has changed.

Use the trial identities and evidence fields from the [Phase A historical print library](autonomous-design.md#21-historical-print-library-and-knowledge-import). Link imported and monitored evidence for the same print to one trial. Keep separate attempts distinct even when the slice digest matches.

1. Monitor only on request through the user's client. Bind a session to a confirmed printer and job, recording how the match was established. Use read-only status and separately requested camera snapshots. Save only selected timestamps, state transitions, progress, warnings and visual uncertainty. Stop on completion, cancellation, user stop, identity change or a bounded connection failure. Never follow a replacement job or issue printer controls.
2. Store a separate physical observation with job revision, plate, slice digest, frozen process, feature, orientation, nominal and measured mm, instrument, repeatability and fit outcome. Preserve unsuccessful trials. Migrate SQLite additively and keep older observations readable with missing context marked unknown.
3. Group comparable trials by machine, nozzle, plate, material, effective process, orientation, feature type and nominal size. Distinguish repeated measurements from independent prints. Report counts, signed error (measured minus nominal), median and spread. Show exclusions. With limited data, propose another coupon. Validate any suggested adjustment on a fresh trial before recommending it. Never write compensation automatically.

**Acceptance.** Replay success, pause, warning, camera obstruction, disconnect and job replacement with a fake client. Assert no write calls, no monitoring without a request and no inferred print quality from progress. Verify a 6.00 mm nominal and 5.90 mm measurement gives −0.10 mm. A later profile edit must leave the trial unchanged. Different orientations and unknown legacy contexts must stay outside the matched group.

## Delivery checks

| Review point | Evidence required before claiming coverage |
|---|---|
| Each increment | Run core and optional preview tests per [workspace instructions](workspace.md). Add deterministic positive and negative fixtures, verify numeric results as well as images, and update the [capability matrix](capabilities.md) with remaining limits. Use synthetic or deliberately sanitized examples in CI. |
| First four capabilities | Review one private Studio slice against its matching editable project, settings, selected plate receipt and Studio Preview. Compare the detail gauge thickness map with the actual retained paths. Demonstrate rejection of stale evidence and an intersecting mesh. |
| Medium-priority design tools | Review the rotated bridge fixture, regenerate and measure the coupon, and inspect both exterior and internal photo differences. Keep missing physical evidence explicit. |
| Monitoring and feedback | Exercise replay tests offline first. A separately requested live session and measured coupon trial are required to claim live validation. Keep logs, images and calibration private. |

The suggested fixture tolerances are software test targets. Actual part tolerances, material limits and fit decisions come from each brief and its physical trials.
