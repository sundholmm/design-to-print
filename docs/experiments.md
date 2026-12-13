# Controlled Studio experiments

Use this for single-material vertical detail gauges. Start with a trusted, unsliced Bambu Studio 3MF and its source binary STL, in millimetres. Confirm the local printer profile, nozzle, material and intended build surface. Use one plate, one unrotated object and one mesh. Put the object on the bed in its intended orientation. Disable supports, brim and arc fitting where needed. Keep all other print settings fixed. No printer connection is needed for local slicing.

## Run a matrix

Run `./install.sh --previews` once in the daily workspace. Bambu Studio must be installed in /Applications. The following example assumes a private job called gauge-base containing gauge-base.3mf and model.stl. To prepare it, run `python3 -m dtp demo detail`, import that job's model.stl into Studio, select the exact presets and save an editable project named after the job. Substitute that actual job name below.

```sh
local/preview-env/bin/python -m dtp.experiment run study-01 \
  --template jobs/gauge-base/gauge-base.3mf --mesh jobs/gauge-base/model.stl \
  --widths 0.42 0.32 --heights 0.20 --minimums 85 75 65 --probe-y 1.5 3.5 5.4
```

Classic runs once per width and height. Arachne runs once per minimum bead percentage per width and height. Limit the grid to 24 unique variants. Use `--generators classic` or `--generators arachne` to restrict the set. The generator, nominal wall and fill widths including first-layer widths, layer height and Arachne minimum bead percentage are the only intended changes. First-layer height remains the template value. No stock preset is edited. Each job keeps a distinct editable project and slice, commands' logs, source mesh and variant record. Failed attempts retain their files. Use a fresh name on retry.

An assistant can also call dtp_experiment with name study-01, jobs ["gauge-base"], widths [0.42, 0.32], heights [0.20], minimums [85, 75, 65] and probe_y [1.5, 3.5, 5.4]. Supplying widths requests local slicing. Omit widths, heights and minimums to compare saved jobs only. Restart the client after updating the server.

## Inspect and replay

Use Bambu MCP inspect_print_file on every result with the correct model, plate_index 0, nozzle_diameters, bed_type and include_preview. Save each receipt as inspection.json in its own job. Record the inspected digest and evidence in review.json. Keep checks pending where incomplete. Re-run in a fresh summary directory to include new receipts.

```sh
local/preview-env/bin/python -m dtp.experiment compare reviewed-01 \
  --jobs study-01-01 study-01-02 study-01-03 study-01-04 \
         study-01-05 study-01-06 study-01-07 study-01-08 --probe-y 1.5 3.5 5.4
```

Each input job must contain NAME.3mf, NAME.gcode.3mf, model.stl, plate_1.gcode, result.json, slice.log and review.json. Analysis uses the embedded G-code and requires an identical extracted copy. The summary contains report.md, comparison.csv, results.json, per-job layer measurements and first, middle and top PNGs. The summary is never a printable plate. Inspect actual warnings and layer views separately before any physical trial.

## How to interpret the comparison

Choose increasing Y positions in the original STL coordinate system. Each horizontal scanline must cross the same set of separate vertical features in the same left-to-right order across every layer. The example uses the base, middle and near-tip of all nine fins. The first interval is the accuracy target. For other geometries verify correspondence manually. Equal counts cannot establish correspondence.

The analyzer aligns the project to the STL using translation only, checks triangles to 0.00005 mm per coordinate and compares control settings. It samples each layer 50.1% into its thickness to avoid common mesh vertex planes. The fixed-width estimate uses the circular opening described in [previews](previews.md). Actual retention requires positive extrusion centrelines crossing each interval on every probe and layer. A crossing does not prove continuity, adhesion or a usable part.

For a trial candidate, require all features retained and exactly one annotated path across the first interval on the central probe at every layer. Minimize its worst absolute relative width error, then estimated time and mass. This objective is specific to the gauge. Width annotations do not measure extruded plastic. For lettering or varied geometry choose a representative coupon and inspect gaps and merges. No general optimization or strength claim follows.

Supported inputs are Studio 3MFs with plate 1, one translated part, one filament and relative E with absolute XY linear model extrusion. Unsupported roles, extruding arcs, changed controls or missing layer annotations stop comparison. This is a targeted reader, not a general G-code interpreter. Use trusted Studio files only. Time and mass exclude any extra waste Studio does not report. A processor error such as T65535 remains visible even on a successful slice. The workflow never alters machine end commands, uploads or starts a print.
