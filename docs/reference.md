# Technical reference

## Manual commands

- `python3 workflow.py init radio-v1` creates a fresh job and a local profile if absent. Verify local/profile.json against your hardware. Use a new job name per revision and plate.
- Keep CAD, photos, exports, screenshots, settings, physical results and review evidence under jobs/radio-v1/. Record plate as the sliced plate identifier. Store evidence paths relative to that directory.
- `python3 workflow.py preflight radio-v1` checks the [force and orientation record](mechanics.md) before a mesh exists. `python3 workflow.py design radio-v1` repeats it with meshes and sections before slicing.
- `python3 workflow.py hash jobs/radio-v1/part.gcode.3mf` prints the SHA-256 for review.json after inspection.
- `python3 workflow.py check radio-v1` checks recorded statuses, nonempty evidence files and slice identity. Review the evidence yourself. A changed design requires fresh verification even if the old slice still matches.

## Sharing

Run Git commands only from the development checkout. Commit workflow improvements and sanitized examples only. Keep real projects, credentials and printer-specific calibration local. Ignore rules do not protect secrets pasted into tracked files. Review staged changes before publishing. To share an updated offline copy run `git bundle create ../design-to-print.bundle --all` after reviewing history.

## Offline setup and calibration

Run from your workspace with Python 3.12 or newer including SQLite. These offline commands use only the standard library. The optional visual preview has a separate environment.

```sh
python3 -m dtp setup
python3 -m dtp doctor
```

Setup creates missing directories and copies the example only when absent. Existing users can add process_preset to local/profile.json manually. Doctor reports availability at standard macOS paths, missing profile fields and a bundled BBL machine match. Custom presets and other platforms need manual verification. Doctor is informational and does not connect to either server. In Codex check version, documents and authorized read-only printer status separately. The repository skills are getting-started, solidcraft-review and bambu-slice-review.

After a physical trial run `python3 -m dtp record JOB FEATURE ORIENTATION NOMINAL_MM MEASURED_MM` with the matching active profile. Feature is one of hole, shaft, slot, tab, wall, outer or gap. Orientation is the direction of the measured size relative to the layers: in_plane, across_layers or tilted. Records from any part inform later parts with the same feature type, direction and similar size. Run `python3 -m dtp history` to see private SQLite records and signed deviations. Each observation snapshots the six preset fields at entry time. Verify these match the actual trial. Supply [matched conditions](offline.md#learning-from-coupons) for coupon advice. Earlier profile calibration arrays remain untouched. Back up local/ and jobs/ privately.

See the [roadmap](../ROADMAP.md), [engineering procedure](engineering-v1.md), [architecture](architecture.md), [capabilities](capabilities.md) and [source audit](audit.md).

## Independent export comparison

For one binary STL body in unchanged CAD axes supply expected X Y Z extents, absolute linear tolerance, CAD volume and absolute volume tolerance. Example numbers below describe a synthetic 10 mm cube. Set tolerances from export accuracy and the brief.

```sh
python3 -m dtp mesh jobs/demo/cube.stl --size 10 10 10 --tolerance 0.01 --volume 1000 --volume-tolerance 1 > jobs/demo/mesh.json
```

Exit 0 means the listed comparisons succeeded, 1 reports mismatches and 2 indicates input errors. STL has no unit declaration. Confirm mm from the exporter. Exact shared edges must pair with opposite directions. The normal check tests positive alignment with winding. Signed volume assumes closed, nonintersecting faces. This screen expects one connected shell and holds the mesh in memory. It cannot certify a solid, detect all vertex problems or verify hole locations. Keep the broader mesh review pending until the remaining checks are complete.

## Slice review conventions

For Bambu Studio 3MF, use a positive **one-based** plate number in review.json. Plate 2 means Metadata/plate_2.gcode and MCP plate_index 1. The checker requires exactly one such member and an XY move containing an E word. It streams up to 1 GiB of uncompressed G-code with lines up to 64 KiB. This heuristic may reject other dialects or accept non-depositing moves. Legacy raw .gcode gets only the existing file and digest checks. No parser result proves extrusion or visual quality.

In Codex pass the explicit target bambu_model to inspect_print_file (p2s for the example), selected zero-based plate_index and include_preview when supported. Check the returned artifact digest against workflow.py hash. Capture layer-specific Studio Preview images separately and link them in the toolpaths report. Keep checks pending on missing evidence. The checker verifies neither the content of a report nor its freshness after CAD edits.

## Reversible CAD trials

On a copy, save a JSON object with three keys. Use the complete SolidCraft measure response with summary true for both `before` and `after`. For `trial` use the check_parameters response with summary true and report containing measure and errors. Select the same bodies throughout. Record parameter names, values and expected effects in the brief.

`python3 -m dtp trial jobs/demo/cad.json Block z 10 11 --tolerance 0.001` checks a change from 10 to 11 mm in Z extent with 0.001 mm tolerance. The utility checks unique names, closed positive solids, stable body set, rebuild errors, the selected extent and exact equality of restored body summaries. It deliberately flags numeric drift for investigation. Matching summaries cannot prove identical topology or preservation of individual features.

## Interface review for new jobs

New jobs use schema 3, which adds a `mechanics` record that must be classified as functional or decorative. Schema 2 reviews stay readable. See the [migration notes](mechanics.md#schema-and-migration). Every schema starts with an undecided fit plan. Use `{"kind":"standalone","interfaces":[]}` only when there are no mating features. For a full part with even one mating interface, set fit_plan in review.json as in this example. Add one entry for every joint.

```json
{
  "kind": "assembly",
  "interfaces": [
    {
      "name": "locating pin",
      "scale": 1,
      "spec": "pin-spec.md",
      "dimensions": "resolved",
      "result": "passed",
      "observation": "pin-physical-trial.md"
    }
  ]
}
```

For the first test use kind `coupon` with name, scale and spec. The fit check for that job covers faithful reproduction of the intended test geometry. No prior trial is required. Keep every other review and permission step. For a full part, mark dimensions resolved only after verifying all fit-critical inputs. Mark passed only after a physical trial matching the interface and process. Copy its evidence into the current private job. A failed trial, guess or absent observation keeps the full review incomplete. Explicit user acceptance of risk can be documented in limitations, never converted into a passed trial or implicit dispatch approval.

The checker also validates numerical snap declarations and the referenced mesh digest as described below. Reviewers must check coverage, source quality and correspondence to the actual print. Earlier reviews without schema or fit_plan retain legacy checks. Add schema 2 and fit_plan to reassess them on a new revision. CAD trial snapshots now require positive integer face counts for every body. Any change during a sweep needs investigation even if the body later restores.

## Snap interfaces

Use an interface named for the snap and add a `snap` object to it. Names containing the words snap, snapfit, clip or latch also trigger this check. Use the explicit object for other names and languages. Run `workflow.py design NAME` before slicing and `workflow.py check NAME` after review. The first coupon needs no earlier print. It does need a defensible target.

- Use `basis` of `replacement` with a job-relative `reference` file for an existing part. Use `new` only for an original design. Record `mesh` (job-relative STL), `sha256` of that STL, `sections` and `flex_review` (job-relative evidence files).
- Provide four records called `root_width`, `root_thickness`, `hook_width` and `hook_thickness`. Each follows this illustrative format. Use a documented comparison tolerance and leave unsupported values pending.

```json
{"target_mm": 3.2, "cad_mm": 3.19, "tolerance_mm": 0.03, "basis": "measured", "source": "measurements.md", "datum": "Across the outer flat immediately above the root blend"}
```

- Replacement dimensions must be measured. A new design may use `specified`. Record positive `travel_mm` and `available_mm` for one arm in the same direction. Document interference through motion including any fastener, free length, layer orientation, stress concentrations, insertion force and recovery checks. Compare with the last failure. Mark the interface `result` as `failed` if a trial fails.
- Link the snap to a feature in the [mechanics record](mechanics.md) through the feature's `interface` name. The feature's opening and hook span give the inward travel per side at the contact point and, with the distances from the root, at the free tip. A declared `travel_mm` below that value is an error, and root sections must agree. A file named `flex_review` and free space do not demonstrate strength. A full part needs a matching physical trial with insertion force, recovery and retention observed separately.
- The checker compares declared dimensions and travel. It cannot infer an undeclared mechanism, measure the STL for you, validate an assertion about a reference, or prove that a clip will survive. An unresolved replacement can be explored in separate CAD and analysis slices. Hold printing until the evidence is reconciled.
