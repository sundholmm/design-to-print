# Force and print orientation review

A part can slice cleanly on its most convenient bed face and still break the first time it is used. Printed layers are weakest when a load pulls them apart. This review makes print orientation an engineering constraint from the first concept. It starts before CAD and is enforced again on the actual plate.

The review is bookkeeping and geometry. It flags risk and holds release until the evidence matches. It cannot calculate strength. Only a matching physical trial shows that a feature survives.

## When it applies

Every new job starts with `"classification": "pending"` in the `mechanics` record of review.json. Decide before CAD.

| Classification | Use for | What the gates need |
|---|---|---|
| `functional` | Snaps, clips, brackets, mounts, latches, bosses, hinges, hooks and any other loaded feature | The full record below |
| `decorative` | Ornaments and parts that carry no load | A short `exemption` reason. Nothing else |
| `pending` | Function not yet known | Nothing passes until it is classified |

`dtp_quality` returns a `mechanics` hint when the brief mentions loads, flexing or fits. A hint is a reminder. The assistant classifies the part from the actual brief. A functional record needs at least one critical feature with at least one critical load. A decorative exemption is rejected when the fit plan declares a snap, clip or latch.

## Before CAD

Record these in the job brief and in the `mechanics` record. Ask only for information that changes the design. Keep unknowns as `unknown`. Derive a range only when it can be justified.

1. **Function.** Purpose, contact, restraint, permitted motion, assembly order and service environment.
2. **Loads per critical feature.** Installation, operation, retention, removal and credible abuse or repeated loading as applicable. Include screw insertion, vibration, heat and creep where relevant. Each load has a region of application, a restraint, a direction in part coordinates, a magnitude or displacement with units, a source, a confidence, repetition, consequence and a critical flag.
3. **Likely failure.** The fracture location, the failure mode, the local tensile axis in part coordinates and the layer interface that could open or shear. Record each arm separately, including opposing arms and load reversals.
4. **Poses.** The current pose, a tilt near 45° and a side pose near 90°, each defined from a named datum. Add other tilt axes and roll where they matter. A pose that needs supports still gets analysed. List an infeasible pose with its reason.
5. **Decision.** A provisional pose with reasons, or `"status": "exploratory"` with the experiment that will resolve the unknowns.

### The push is not the tension

A sideways push on the tip of an arm bends it. The material at the root is pulled **along the arm**. Comparing only the push direction with the build direction would recommend printing the arm upright, which is the worst pose for it.

![Load path, layer planes and possible crack for an upright, tilted and sideways snap arm](mechanics-loads.svg)

Grey lines are layer planes. The bar is the local tensile axis from the root. The arrow is the push. The dashed line is the plane a crack could follow. The gate asks for the local tensile axis and notes when it merely repeats an insertion push.

### Alignment indicator

For a known tensile axis the tool rotates the unit axis into the pose and takes the absolute value of its bed Z component. Translation never affects a direction. Sign and length of the axis do not matter.

| Alignment | Flag | Meaning |
|---:|---|---|
| 0.80 to 1.00 | high | Tension mostly crosses layers. A conflict for a critical feature |
| 0.35 to 0.80 | partial | A stated disadvantage. Compare it with the alternatives |
| 0.00 to 0.35 | low | Tension mostly runs within layers |

The bands are review cues. The number is not a stress, a strength, a safety factor or a pass. Shear, torsion, combined loads, creep and unknown modes are listed separately as unassessed and need their own evidence.

## Compare poses before print convenience

Compare risk at every critical feature first. Then compare bed stability, first layer, supports and removal access, bore and seat accuracy, bridging, seam placement, contact scars, warping, visible finish, cost and time. Each feasible pose needs a note for all ten topics in `convenience`.

- Nothing is averaged. One vulnerable arm among four is named.
- No pose wins automatically. Sideways and 45° are candidates like any other.
- A pose that needs inaccessible support, for example inside a bore, cannot be selected on low alignment alone.
- When every pose carries a conflict, compare a split with a separately oriented clip and sleeve or a standard fastener. Record the joint, new fit, load path, assembly access and replacement for each option. Inserts and magnets are optional and only when the function calls for them. Never substitute a different design silently.

Run `python3 -m dtp mechanics report JOB` to save `mechanics/table.md` and `mechanics/loads.svg` in the job. Show both before asking for a design decision. This is the table for the bundled [example record](mechanics-example.json).

| Pose | Tilt | Feature | Failure mode | Alignment | Flag | Supports | Conflicts |
|---|---:|---|---|---:|---|---|---|
| upright | 0° | arm-1 (critical) | tension | 1.00 | high | none | arm-1 tension crosses layers (1.00) |
| tilt | 45° | arm-1 (critical) | tension | 0.71 | partial | removable | |
| side | 90° | arm-1 (critical) | tension | 0.00 | low | removable | |

**Selected pose** — side. **Controlling load** — arm-1-insert. **Weakest region** — arm-1 root. **Mitigation** — 0.5 mm root blend and four walls through the root. **Next physical check** — full-scale coupon in this pose for insertion, spring-back, retention and removal.

Rejected upright because root tension crosses layers at 1.00 despite the best bed face. Rejected tilt because of partial alignment and support scars under the hook.

State which values are measured, which are CAD assumptions, which are geometric predictions, which come from sliced paths and which were observed physically.

## Stages

One review runs behind every entry point. `python3 workflow.py STAGE JOB` and the client tool `dtp_review` return the same errors and notes.

| Stage | Command | Required |
|---|---|---|
| Preflight | `workflow.py preflight JOB` | Classification, function, loads, failure modes, pose alternatives and a decision. Works before a mesh exists. Earlier failures of the same feature type are shown |
| Design | `workflow.py design JOB` | Preflight plus mesh digests per printed object, section evidence, root thickness, width, radius and bend length, snap travel from the opening and hook span, motion evidence, intended material and process, and a current table and diagram |
| Check | `workflow.py check JOB` | Design plus the actual pose of every object in the slice, path previews, material and process read from the slice, the slice digest and matching physical trials |

Exploratory work may pass preflight and design with its unknowns printed as notes. It is never labelled production ready. An exploratory record passes the final check only for a coupon.

A first coupon needs no earlier pass of the same coupon. It may test a risky pose. The tension warning is then printed as a note and the result says `coupon trial only`.

### Geometric clearance and elastic capacity

These are reported separately. For a snap give `opening_mm`, `hook_span_mm`, optional `seated_span_mm`, `clearance_mm` per side and `sides`.

```sh
python3 -m dtp mechanics snap 9 9.6 --clearance 1
python3 -m dtp mechanics snap 9 10.8 --clearance 1 --seated 9.2
```

A 9 mm opening needs 0.30 mm inward travel per side for a 9.6 mm hook span and 0.90 mm for 10.8 mm. With 1.0 mm of room both report `geometric_clearance: sufficient` and `elastic_capacity: unverified`. Room to move does not show that the arm recovers. Seated interference is reported on its own because it keeps the arm deflected in service. A declared snap `travel_mm` below the travel derived from the spans is an error.

### Slice review

For each printed object record `name` as it appears in the slice, the job-relative `mesh` in part coordinates with its `sha256`, the `pose`, an instance `count`, `previews` for `first_layer` and `root`, and a `paths` decision with evidence. For an STL exported already rotated, add `export`, `export_sha256` and `export_rotation`.

The check reads each placed instance from the sliced 3MF and compares its layer normal with the selected pose within 1°. Turning a part about the bed normal is arrangement and is accepted. It reports each wrong object by name, including one wrong duplicate or one wrong part on a shared plate. Objects on the plate that the record does not list are errors. Scaled, mirrored or unreadable transforms and raw G-code stay pending. Object process overrides must equal the recorded `overrides`. `binding` holds the material and process names found in the slice and the slice digest.

Inspect path continuity at roots, seams, walls, tiny starts, supports, unsupported ledges and first-layer contact for each object. The checker confirms the previews and decision exist. The reviewer judges them.

### Physical evidence

A full part needs a passed trial for every critical load of every critical feature. Snaps, clips and latches also need measured `recovery` and `retention`. A trial counts only when all of these hold.

- The observation file is inside the job and its digest is unchanged.
- Material and process equal the binding.
- The trial `alignment` equals the feature's alignment in its pose within 0.05.
- Root thickness, width, radius and bend length equal the feature's section within 0.05 mm.
- Tested `travel_mm` is not below the required insertion travel.

An `equivalence` with a reason, an evidence file and `covers` may document why a different material name, process name, pose or section is equivalent. It never covers smaller tested travel and never turns a failed or pending result into a pass. A larger variant cannot inherit a pass from a smaller one. Changing mesh, pose, material, process or slice invalidates the dependent checks.

## After a failure

```sh
python3 -m dtp mechanics fail clip-r2 arm-1 \
  --fact "Arm broke on first insertion under light pressure" \
  --fact "Fracture flush along a layer at the flange" \
  --hypothesis "Root bending opened a layer interface"
```

The command writes the observation into the job with facts and hypotheses under separate headings. It marks the linked interface failed, sets the fit and manufacturing checks to fail, invalidates approval of that revision and stores the failure in the private history under local/. The client equivalent is `dtp_mechanics` with action `fail`.

The history stores conditions, not parts: feature kind, failure mode, layer alignment, root section, travel, bending strain, material and process. The source job is kept for audit and never matched. Snaps, clips, latches, hooks, hinges and cantilevers share one history because they fail alike. Strain is 1.5 × root thickness × tip travel ÷ bend length², the outer-fibre value for a straight rectangular cantilever. It is a screening number and not a material limit.

Every later job with a critical feature of that type shows the failure at preflight. Unless its alignment or strain is below 80% of the failed value, it must cite the failure in `prior_failures` with a comparison file, an explanation and what `changed` among geometry, pose, load_path, material and process. A different material or process alone does not clear it for a full part. Change geometry, pose or load path, or pass a matched coupon first. A coupon that changes one variable remains reviewable because it is the experiment.

A fracture flush along a layer is consistent with root bending opening a layer interface. It does not prove a specific material or bonding defect. Keep causes as hypotheses until a trial separates them.

## Exceptions

When the governing instructions allow the user to accept a risk, record it in `exceptions` with the exact `revision`, `plate` and slice `sha256`, a reason and an evidence file. The check prints it as a note. The missing or failed evidence stays listed and the result stays incomplete. An exception for another revision, plate or slice is an error. Nothing here dispatches a print.

## Orientation studies

`dtp_improve` in orientation mode still compares six axis directions by bed contact and exposure. When the source job has a functional record it also reports tensile alignment for every candidate and adds 45° tilts about X and Y as analysis rows that need supports. If the geometrically favoured pose puts critical tension across layers, the study ends with status `conflict` and no preferred pose. Jobs without a record behave as before. See [correction studies](improve.md).

## Offline verification

No printer, CAD or private data is needed.

```sh
python3 -m dtp mechanics preflight docs/mechanics-example.json
python3 -m dtp mechanics poses docs/mechanics-example.json
python3 -m dtp mechanics snap 9 10.8 --clearance 1
python3 -m dtp mechanics failures --kind snap
python3 -m unittest -v tests.test_mechanics
```

The client tool `dtp_mechanics` offers `preflight`, `poses`, `snap`, `report`, `fail` and `failures`. `dtp_choices` has a `mechanics` stage for the decision.

## Schema and migration

- New jobs use review schema 3 with a `mechanics` record at version 1. Schema 3 never passes without a classification.
- Schema 2 reviews stay readable. Without a record they pass as before unless the fit plan declares a snap, clip or latch. Those need a record at both the design and final checks.
- Reviews without a schema stay on legacy checks and print a note. Add a record before changing or releasing a functional part.
- To migrate, add `"mechanics": {"version": 1, "classification": "pending"}` to review.json, classify the part and run `python3 workflow.py preflight JOB`. Set `"schema": 3` once the record is complete.
- A record on an older review is always validated in full.

Record fields are `version`, `classification`, `exemption`, `status`, `experiment`, `function`, `features`, `poses`, `selected`, `split`, `prior_failures`, `objects`, `binding`, `physical`, `exceptions` and `report`. The [example](mechanics-example.json) shows the fields needed at preflight. A pose takes a proper 3 by 3 `rotation` from part to bed, or an `axis` and `angle_deg` with optional `roll_deg` about the bed normal, plus an optional `translation_mm`.

## Limits

- The alignment indicator covers one tensile axis per feature. It ignores stress level, notch effects, wall count, infill, material and temperature.
- The checker cannot find loaded features that the record omits. It cannot measure sections, read previews or judge an observation.
- A rotated export is compared by sorted coordinates per axis. A symmetric part can match in more than one rotation, so confirm identity by eye.
- Per-object poses are read from Bambu Studio 3MF archives. Other slicers and raw G-code stay pending.
- Failure history is local to one workspace. It matches by feature type and severity only. The 80% threshold and the cantilever strain formula are review cues. Tapered or curved arms need their own assessment.
