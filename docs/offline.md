# Offline design and plate studies

These tools work without a printer connection. Use a fresh name for each job and keep inputs under jobs/ or local/. The examples use fictional dimensions. Use the preview Python for CAD, photos, geometry and Studio work. In a daily workspace run commands from its root.

## Conversation

The assistant continues agreed work after a short acknowledgment. At decisions and handoffs it should show a native question with the recommended option first. The client owns the buttons. The bridge advertises this behavior at initialization and offers `dtp_choices` for brief, design, mechanics, geometry, plate, conditioning, review and delivery. A client without a question UI can show the returned numbered list. Explicit authorization is separate for actions on hardware. Reconnect existing clients after an update.

`dtp_review` runs the same preflight, design and check gate as `workflow.py`. `dtp_mechanics` covers the [force and orientation review](mechanics.md). The client bridge exposes the same studies through `dtp_reference`, `dtp_patterns`, `dtp_forms`, `dtp_engineering`, `dtp_path_view` and the planning-only `dtp_benchmark`. CLI build flags correspond to the bridge's build boolean.

## Photo measurements

Mark four corners of a known rectangle in a single plane, clockwise from the top left. Use pixels after applying the photograph's orientation. Mark the two endpoints of each requested measurement in that plane. For example, put the following in jobs/reference/plane.json alongside front.jpg.

```json
{
  "photo":"front.jpg", "size_mm":[120,80],
  "corners_px":[[20,20],[620,20],[620,420],[20,420]],
  "features":{"length":[[20,20],[620,20]],"width":[[20,20],[20,420]]}
}
```

Run `local/preview-env/bin/python -m dtp.reference measured reference`. Review the yellow reference outline and red measurements in jobs/measured/overlay.svg. To overlay a local model.stl section in cyan, add `"section_mm":5,"origin_mm":[0,80]` to the input. Section height uses model Z. The origin locates model XY zero in the rectangle, right and down in mm from its top left. Model +Y points up. All features must fit within the reference. The SVG embeds a private photo copy.

Use facts.json as estimated input to [design intake](studies.md) after visual review. This tool uses a planar projective transformation. It cannot recognize unmarked features, correct lens distortion or infer depth. A scale outside the feature plane cannot establish mating dimensions.

## Parametric bodies and fit

```sh
python3 -m dtp.patterns concept enclosure --length 60 --wall 3 --gap 0.2 --radius 5
local/preview-env/bin/python -m dtp.patterns guide slide --build-cad
local/preview-env/bin/python -m dtp.forms options --payload 52 24 15 --radii 0 5 8 --objective touch --build
```

| Family | Separate bodies | Review focus |
|---|---|---|
| enclosure | Case and cap | 6 mm skirt engagement, nominal radial clearance, seat and removal |
| slide | Open channel and runner | Swept lateral clearance, lift-out and end stops |
| snap | Hook and keeper | Rigid interference, approximate deflection, strain and release access |
| bracket | Two-hole angle | Driver space, bending direction and root |
| adapter | Two pairs of holes on a plate | Pitch change, head room and edge distances |
| cables | Five open slots | Jacket clearance and touch edges |

These are synthetic studies. Length, wall and applicable per-side gaps use mm. Enclosures accept a case radius of zero or wall plus 1 through 10 mm. Other dimensions are fixed by the pattern. Check study.json and the named CAD parameters before reuse. Build mode saves staged volume checks, native CAD, STEP, STL, views and a reversible length trial per body. The cap check samples three sections. The slide uses the convex runner's straight sweep. The snap checks a rigid overlap and estimates strain for an ideal cantilever. Flexed motion, release, fatigue and actual retention remain open.

The forms command compares 2–8 corner radii with constant wall thickness. Include allowances in the centred rectangular payload. Corner interference excludes a form before ranking. Choose touch for the largest feasible radius, material for the least nominal solid volume or capacity for usable volume. The cap receives the matching inside radius plus gap. Assess actual grip and edge finish separately.

## Engineering calculations

Run `python3 -m dtp.engineering ACTION local/input.json`. Use a separate JSON object per action.

- **fit** uses `{"opening":{"feature":"slot","orientation":"upright","nominal_mm":2.2,"tolerance_mm":0.05},"insert":{"feature":"blade","orientation":"flat","nominal_mm":2,"tolerance_mm":0.05}}`. Symmetric tolerances widen to include recorded extremes from the same saved profile, feature, orientation and nominal. Check the returned observation IDs for matching conditioning and overrides. Per-side clearance assumes centring.
- **beam** uses `{"length_mm":100,"width_mm":10,"thickness_mm":10,"force_n":10,"modulus_mpa":2000,"concentration":1}`. This is a fixed solid rectangular beam with a transverse tip load. The example inputs are illustrative. Supply a direction-appropriate modulus and a justified stress factor. A span below eight thicknesses is rejected. Deflection over 5% of span is flagged. This approximation cannot certify an FDM part.
- **archives** uses `{"jobs":["cup-a","cup-b"],"per_kg":20,"per_hour":1,"objective":"cost"}`. Read actual embedded Studio estimates for the same mesh, placement, Studio version, printer, plate and material. Compare total time, mass and cost alongside changed settings. Review process and finish before adopting a cheaper setting.
- **compare** accepts the example below. Use equivalent outcomes and rates in the same currency. Add plates to a candidate to include separate startup times. Supply time inclusive of preparation. Compare orientation, infill, layer height and joint alternatives with recorded settings. Constraints are reviewer declarations. Omitted or failed constraints exclude an option. Objectives include cost, seconds, grams, stress_mpa with a beam object, or finish_penalty using comparable 0–10 observations. Lower is preferred. Ties remain visible.

```json
{"per_kg":20,"per_hour":1,"objective":"cost","candidates":[
  {"name":"shared","constraints_met":true,"plates":[{"time":"32m 10s","mass_g":12}]},
  {"name":"separate","constraints_met":true,"plates":[{"time":"17m","mass_g":6},{"time":"19m","mass_g":6}]}
]}
```

## Learning from coupons

For an actual measured dimension, add `--conditions` to `python3 -m dtp record JOB FEATURE ORIENTATION NOMINAL_MM MEASURED_MM`. Supply JSON such as `'{"material_lot":"PLA sample A","conditioning":"sealed since drying","process":"0.20 mm, three walls, no other overrides"}'`. Describe the effective process and any overrides. Use the same `conditions` object alongside `opening` and `insert` in the fit calculation. Record only measurements from the named trial under the actual profile.

The fit envelope still includes comparable extremes. Directional advice uses only exact matches on profile, feature, orientation, nominal dimension and conditions. It takes the median reading error within each job and then the median across jobs. For at least two distinct jobs per feature it suggests testing the inverse of the estimated total gap error on a coupon. For example, an opening 0.10 mm undersize and insert 0.05 mm oversize suggest comparing the original gap with a 0.15 mm larger total gap, subject to allowed dimensions. Check that the samples are independent and inspect matched IDs. Legacy and unlabelled observations cannot drive this suggestion. No dimensions, presets or fit verdicts change.

## Mixed processes on one plate

Use `dtp_mixed_plate` with a fresh name and objects mapping, or save this example mapping in local/plate.json and run `local/preview-env/bin/python -m dtp.mixed combined local/plate.json`. Names refer to trusted jobs containing model.stl and NAME.3mf. The settings below illustrate differences. They are not filament prescriptions.

```json
{
  "detail":{"layer_height":"0.12","wall_loops":3,"top_shell_layers":7,"bottom_shell_layers":5,
            "sparse_infill_pattern":"gyroid","sparse_infill_density":"15%","seam_position":"back","ironing_type":"top"},
  "base":{"layer_height":"0.2","wall_loops":4,"top_shell_layers":5,"bottom_shell_layers":4,
          "sparse_infill_pattern":"gyroid","sparse_infill_density":"25%","seam_position":"aligned","ironing_type":"no ironing"}
}
```

For an editable project without launching Studio, add `--prepare-only` or set `prepare_only` to true. For a read-only check of a completed mixed job run `local/preview-env/bin/python -m dtp.mixed combined --replay` or `dtp_replay_plate`. Replay checks the bound files, repeats registration and compares the object path measurements.

The first job supplies the plate process. Differences in the eight illustrated fields are promoted to object settings, then explicit choices take precedence. Other settings must agree. Keep the same installed machine, nozzle, material, plate and first layer. Use by-layer printing, a rectangular bed without exclusion regions, 2–16 separate plain objects, one filament and linear paths without supports or auxiliary extrusion. Use the actual Studio workflow for painted parts, modifiers, brims, supports and complex placement. Never relax the dedicated [guide comparison](slot.md).

The layout uses 10 mm between bounding boxes and a 10 mm edge margin. It can reject a set that might fit with manual placement. Both archives must preserve each mesh, transform, identifier and override. The checker groups commands by object before testing Z increments. The wall witness samples the second layer at mid-depth and can be inconclusive on irregular shapes. Ironing is checked by path role. Inspect shell thickness, infill, seams, finish, clearance and first-layer differences in the final combined slice. A preserved setting alone cannot establish path quality.

Review plate.json, paths.html and both archives. Run `python3 workflow.py check combined` after recording evidence. A new review starts pending. Nothing transfers print approval from a source job.

### Mixed plate results

In a two-part Bambu Studio test, both objects shared a 0.20 mm first layer. The exported G-code showed different settings on subsequent layers.

| Part | Layer increment after layer one | Walls sampled on layer two | Ironing paths |
|---|---:|---:|---|
| Guide | 0.12 mm | 3 | Present |
| Blade | 0.20 mm | 4 | Absent |

## AMS 2 Pro

Run `python3 -m dtp drying local/load.json` or use `dtp_drying`. The four entries correspond to display slots 1–4. Use null only for known empty slots and `{"family":"unknown"}` for an unidentified spool. Pass a sanitized observation, never a connection file. A single-part layer review also reads and hashes an optional ams2.json in the job.

```json
{
  "slots":[{"family":"PLA","storage":"sealed"},{"family":"ABS","storage":"exposed"},null,null],
  "target":2,"idle":false,"drying":false,"rh_percent":33,"air_c":23.9
}
```

This example must hold. Air humidity and temperature cannot establish filament moisture. The [manufacturer specification](https://store.bblcdn.com/s3/default/02bc9c24b207476a9608a314b8039509/AMS_2_Pro-EN.pdf) lists a 65 °C ceiling and identifies ABS, ASA, PA, PC and several other materials as requiring higher temperatures for complete drying. Never truncate a hotter recipe to 65 °C. Check feeding compatibility separately. Confirm power and unobstructed ventilation with the [AMS manual](https://csm.bblcdn.com/hub/default/eb0dbb24ea55483a8c9d5eead4443b75.pdf).

Use family, exact grade, spool_max_c and storage (unknown, exposed, sealed or dried_and_sealed). A recipe requires c, hours and source from applicable grade-specific AMS guidance. Supply it with the slot or store entries in local/ams2-recipes.json keyed by exact grade, each containing family and recipe. No generic heat cycle is assumed. The operator checks source applicability. The tool holds a mixed load unless every loaded spool has the same verified inputs, grade and recipe. It also requires idle, power_ready and vents_clear set true and drying set false before even proposing a cycle. These are conservative workflow choices. The planner cannot start a cycle or declare a spool dry.

## Regression and visualization

Run `python3 -m dtp.benchmark --phrasing` or `dtp_benchmark` with `phrasing: true` for 16 hand-written planning cases. These are fixed regression examples. Evaluate unseen real briefs separately. See the [organizer case](organizer.md) to compare saved plate evidence.

- `python3 -m dtp.benchmark` checks 60 deterministic brief variations, equally split between plans, infeasible constraints and clarification. The cases exercise a bounded vocabulary.
- `local/preview-env/bin/python -m dtp.benchmark --build bench` additionally builds the 20 feasible tray and cup cases in private jobs. Add `--tray-template NAME` to slice ten trays using a trusted 120 × 80 × 42 mm template. The benchmark can try concentric bottom fill on a separate revision if monotonic fill leaves gaps. See cases.json and summary.json. Counts describe only the requested checks.
- `local/preview-env/bin/python -m dtp.repair trial source --retry-fill` enables that same single fill trial on a verified tray. It preserves geometry, retains the original gap evidence and checks divider paths again. It can be combined with a permitted divider repair.
- `python3 -m dtp.path_view JOB layers-FOLDER` checks source hashes and writes a local HTML viewer. Drag to rotate, scroll to zoom, step between sampled layers and toggle role filters. Gold dots mark outer starts. Red lines indicate reported unsupported spans after support where assessed. The mixed viewer shows sampled object paths without span analysis. Both use projections of commanded lines and cannot replace Studio Preview.

**macOS** — Studio may initialize graphics even in CLI mode. The shared launcher refuses export in the Codex seatbelt sandbox before spawning Studio. Use an approved graphics session for new exports. Continue with existing archives if unavailable. Never retry a crashed Studio process or suppress system crash alerts.
