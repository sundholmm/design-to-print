# From idea to checked geometry

Ask about intended use and real constraints. Choose reversible design details yourself. Begin with a short description, references or both. The client tool `dtp_design` and the CLI create fresh private studies. Planning uses standard Python. Building needs the preview environment and SolidCraft CLI. The client bridge also supports planning with standard Python.

```sh
python3 -m dtp.design desk 'Three-pocket tray to fit 120 x 80 mm. Middle 40 mm side 35 mm'
python3 -m dtp.design desk-sized 'Height 42 mm' --resume desk
local/preview-env/bin/python -m dtp.design desk-build --resume desk-sized --build
python3 -m dtp.design pencil 'Lightweight pen cup span 65 mm depth 85 mm opening 60 mm'
local/preview-env/bin/python -m dtp.design pencil-build --resume pencil --build
```

The first command stops for missing height or depth. Review the extracted facts against the conversation and photos before building. Read `jobs/NAME/brief.md`, `requirements.json`, `candidates.json` and `report.md`. A follow-up study adds answers and checks prior file hashes. Resolve a changed constraint explicitly in a new brief. A study never modifies an open document. A build creates separate candidate jobs with pending schema 2 checks.

## Measurement pictures

Please give the missing size in millimetres.

### 1. Tray and pockets

![Tray with A along the long edge, B front to back, C bottom to rim, D inside a side pocket and E inside the middle pocket](measure-tray.png)

| Letter | What to measure |
|---|---|
| A | From the left outside edge to the right outside edge |
| B | From the front outside edge to the back outside edge |
| C | From the bottom of the base to the top of the rim |
| D | Smallest width you need between the inside walls of each side pocket |
| E | Smallest width you need between the inside walls of the middle pocket |

Already recorded for the tray above are A ≤ 120 mm, B ≤ 80 mm, D ≥ 35 mm and E ≥ 40 mm.

Copy this template and use `?` for anything you can't measure.

```text
C =
```

### How to handle replies

Map C to `height`. If the user supplies the inside depth instead, sketch from the inside floor to the rim and use `depth_min`. For multiple groups, continue lettering across pictures and put all missing letters in one block at the end. Show the full key on every follow-up and ask only for missing letters. The bridge returns a PNG followed by the label table with the study's `measurement_guide` when a standard diagram applies. The CLI saves it in the job. The assistant maps chat answers to named facts before resuming. For other features or a different layout, draw the matching picture before asking. Check existing answers first, especially for custom parts such as faceplates that stay outside automatic modeling.

## Capturing intent

The assistant interprets descriptions and photos. The parser recognizes numeric dimensions in mm, cm or in following a label, and tray dimensions in length × width × height order. Use `--facts '{"height":42,"side_min":35,"center_min":40}'` for extracted mm. A CLI value can also be an object such as `{"value":4,"unit":"cm","source":"front view, user measurement","confidence":"measured"}`. Use `--photos reference/front.jpg` for a file already under jobs. Originals are copied and hashed. For annotated coplanar features, use the separate [photo measurement tool](offline.md#photo-measurements) before intake.

The parser handles repeated units and mixed dimensions such as “12 cm × 80 mm × 4 cm”. Assembly requests return candidate study patterns and keep automatic builds on hold. The parser also recognizes “three compartments”, “centre”, and dimensions such as “120 by 80 mm”. Extracted photo facts need a source. Assembly cues such as “slides into” hold the study for interface measurements.

The assistant must check omitted constraints, unusual language, negation, tolerances, ergonomics and environment. Keep unknown measurements unresolved. Photos with no purpose prompt for the outcome. A style reference alone needs no scale. A faceplate or other real interface stays in the [fit workflow](engineering-v1.md). Removable dividers require retention and clearance design. They exclude automatic fixed construction when mandatory.

## Design intent

Pass the assistant's extraction as `intent` to dtp_design or `--intent` on the CLI. Keep sourced dimensions in facts. The parser also recognizes common requests to remove partitions. An example that must hold for a fit trial follows.

```sh
python3 -m dtp.design movable 'Three-pocket tray 120x80x42 mm middle 40 mm side 35 mm' --intent '{"required":["removable_dividers"],"prohibited":["fixed_dividers"],"interfaces":["blade and slot"],"freedoms":["corner finish"]}'
```

Tray candidates provide `three_pockets` and `fixed_dividers`. Cup candidates provide `open_top` and either `round` or `square`. Unsupported requirements, unknown exclusions and unresolved interfaces hold automatic builds. Freedoms are recorded preferences and cannot override constraints. The study saves intent in requirements.json and the brief. Resume adds constraints. Start a separate brief to change an existing requirement. Compare the extraction with the original wording before any build.

## Choosing a pattern

- **tray-v1** uses the [three-pocket loop](redesign.md). Specify length, width, side_min, center_min and height or depth_min. A maximum footprint is used at its limit. The strategy compares nominal wall choices and minimizes displaced solid volume or maximizes clear capacity. A fixed wall removes that freedom. The seed divides the available span equally. The loop checks the exported sections before moving the dividers.
- **cup-v1** is an open, dry desk accessory. Specify outside span and height or depth_min. Diameter locks a round cup. Otherwise round saves shell material and square offers more usable area and a corner for the seam. Optional opening_min limits the free wall thickness. Named dimensions range from 1 to 300 mm at 0.001 mm resolution. Leave 5 mm of opening and 1 mm of depth. The origin is at the centre of the base. The blank and subtraction are measured separately. The height is varied and restored on copies. CAD bounds, closure, face count stability and volume, STL volume, contour size and sampled sections are checked. The curved export uses a 0.01 mm chord target and 0.025 mm contour allowance for tessellation.
- Both families accept wall, wall_min and floor. Unspecified dimensions are design choices. The defaults are a 3 mm floor and a 2–3 mm wall search range. Confirm these against actual use, material, [geometry screen](screen.md) and [layer evidence](layers.md). Nominal checks cannot establish printed clearances, strength or stability.

To recover an interrupted tray study with a measured failed opening, run `local/preview-env/bin/python -m dtp.redesign new-name --resume old-name` with the same dimensional flags. Use the tray study name from result.json. The loop checks saved hashes and re-sections the last measured mesh, then starts a new revision with the correction. No existing files are replaced.
