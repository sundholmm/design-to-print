# Reviewing a Studio slice

Use the preview environment. Keep model.stl upright in mm at Z = 0 and save NAME.3mf and NAME.gcode.3mf separately in jobs/NAME. Record the expected bed face and translated origin independently before checking the paths. This command never dispatches, runs G-code or writes to an existing project.

```sh
local/preview-env/bin/python -m dtp.layers NAME 2 1 4 10 --xy 110 104 --allowance 0.05
```

The example chooses plate 2 and layers 1, 4 and 10. Supply the actual XY translation in mm and a justified comparison allowance in mm. Layer 1 is always included. Add `--footprints` for illustrative widths, or `--filters model roof bridge support` to focus the image. Filters do not change calculations. The client tool `dtp_layers` returns the report location and up to four images.

Layer review recognizes Studio’s floating vertical shell role and a full-turn G3 Z hop with no extrusion or XY endpoint. It records the hop as travel. Extruding arcs remain unsupported. For a rotated placement, export and verify a separately reoriented mesh before slicing. A project-only rotation needs manual registration.

## What to inspect

Each fresh layers directory contains a summary, common-scale PNGs and layers.json. Read the underlying source lines, roles, widths, tool IDs and object annotations. Starts are inferred from interruptions. Check travel, retraction, priming, custom sequences, seam choices, warnings and selected layers in Studio Preview. Compare top and underside with inspect_print_file. Preserve that receipt as inspection.json using the [experiment format](experiments.md). Studio plates start at one and MCP indices at zero.

- Dark outlines show mid-layer STL sections. Model, roof and bridge paths contribute to estimated deposition. Brim, purge and support paths are separate. A missing or extra first-layer area can reveal a reversal, compensation or incorrect placement. The opposite section provides another comparison. Symmetric ends require an independent datum.
- Inspect exposed geometric area and individual unsupported intervals along the actual XY commands. Pink marks remain outside the preceding model and support buffers. Two internal endpoints suggest a possible bridge. One or zero indicate less overlap. These are geometric cues. Adjacent segments, material behaviour and anchor quality require separate checks. Inspect support inside the convex hull for trapped material.
- Absolute XY and relative E, linear moves and recognized Studio annotations are required. The selected archive member must be unique. Unsupported model arcs or incomplete layer counts stop the command. Custom motions, multi-object identity, rotated or multi-plate transforms, sparse infill and physical deposition need manual inspection. A single translated Studio body can be checked against the STL automatically.
- Add a `layer_report` object to review.json with `file` relative to the job and `sha256` from `python3 workflow.py hash PATH`. The checker verifies the report, revision, plate, sources and PNGs. Resolve pending findings and regenerate affected reports. Only a reviewer changes check statuses.

For a missing divider on an eligible tray, the [correction loop](repair.md) checks the entire pocket stack and can rebuild and re-slice a fresh revision.

## Profile and process

Run `python3 -m dtp.profiles` to look for the local profile's exact BBL system presets in the installed macOS Studio catalogue. The reader follows inheritance, checks compatible printers and reports the catalogue version. Custom presets and physical plate, spool and slot confirmation require separate evidence. It never uses network credentials.

For offline comparison, place installed.json in the job. Use the six keys in profile.example.json with lists of observed compatible values, including the separately confirmed plate. Omit notes and calibrations. Missing and duplicate matches stay unresolved. The slice review compares the saved profile, installed evidence, editable project and slice, and flags effective settings changes. A loaded material name alone cannot establish a preset.

`python3 -m dtp.profiles SETTINGS.json INSTALLED.json` previews changes from a resolved Studio settings object. Only add `--apply` after confirmation. The command checks all six proposed values, backs up the old profile locally and replaces it atomically while retaining other keys. No job is updated. The controlled [experiment](experiments.md) checks installed presets before starting Studio and freezes the comparison with each new job.

## Review visible and functional details

An optional features.json describes regions in bed coordinates. Use small regions inside intended features, voids or surfaces on the relevant layer. Include the same file with each compared process variant.

```json
{
  "symptom": "missing letters and visible seam",
  "probes": [{"name":"fin section","layer":4,"line_mm":[[110,107],[140,107]]}],
  "regions": [
    {"name":"front lip","kind":"show","layer":4,"bounds_mm":[110,104,142,105]},
    {"name":"letter stroke","kind":"detail","layer":10,"bounds_mm":[113,115,114,116],"stroke_mm":0.45},
    {"name":"inlay","kind":"colour","layer":10,"bounds_mm":[120,115,121,116],"tool":1}
  ]
}
```

A probe measures each material interval intersecting its segment and how much is covered by model path buffers. Place it perpendicular to an upright thin wall for comparison with the thickness map. Oblique distances can overstate thickness. Other kinds include touch, opening, pocket and roof. The report links observations to command lines and suggests checks and controlled defect trials. Confirm closed letter counters with the [section comparison](previews.md). Check tool-to-spool mapping and compare physical samples under the same lighting. Region hits alone cannot establish finish or readability.

Optional `claims` entries carry decision, value, unit, source, edition, reviewed and expires (ISO dates) and conditions keyed by the profile fields. Only in-scope, in-date, consistent claims remain applicable. The reviewer verifies source authenticity and selects the review interval.

Run `local/preview-env/bin/python -m dtp.compare_layers PATH_A/layers.json PATH_B/layers.json` to compare matching process trials. The command checks inputs and images, excludes unresolved cases and ranks remaining options by unsupported path length after support, support area and outer wall starts on selected layers. Ties remain visible. Set project-specific priorities through [dtp_rank](quality.md) when these proxies do not reflect the intended outcome. Verify time, waste and physical results separately.

## First-layer and end-program diagnostics

On a solid rectangular bed face with a numeric first-layer width and matching outer-wall annotations, the first layer in layers.json includes `rectangular_base`. Its reference moves the outer centreline inward by the configured elephant foot compensation plus half a line width, then buffers it by half a width to account for round corners. Compare the residual missing and excess areas against the raw CAD difference using the same allowance. Zero residual within that allowance still leaves smaller gaps and physical adhesion unverified. The report retains the raw comparison. A difference fully explained by rectangular compensation within the allowance gets a note. Unexplained differences remain pending. The report lists the five largest gap bounds and the total gap count.

The `terminal` record lists T65535 command lines. A single occurrence after modeled extrusion is compared with a five-line window in the project end program. A mismatch or unexpected location requires review. A match establishes provenance only. Check the installed preset, slicer log and printer compatibility separately.

If slice.log is present, its digest and diagnostic line numbers enter the report. An exact process_T warning with the matching command window and installed machine evidence stays visible as an advisory. Other recognized warnings or errors remain pending. A reviewer still owns slicer compatibility. Optional ams2.json adds conditioning advice. See [offline viewer and material checks](offline.md).
