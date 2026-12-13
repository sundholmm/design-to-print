# Autonomous design plan for capabilities 9–21

The [roadmap](../ROADMAP.md) combines these thirteen capabilities with [eight engineering checks](engineering-plan.md). This is a proposed design for the workflow. The [capability matrix](capabilities.md) records current coverage.

## What the user experiences

> Make a three-pocket desk organizer like this photo. It must fit a 120 × 80 mm space. The middle pocket needs 35 mm of clear width. Use as little material as possible.

The system records the envelope as an upper bound and the pocket width as a minimum. It treats the photo as a style reference unless the user needs a dimensional replica. It asks what the other pockets must hold and how deep they need to be if those answers affect function. It can choose the corner style and explore pocket layouts without asking the user to select wall counts or slicer settings.

The result shows the recommended design, why it won, the closest alternative, what was checked, and any remaining action. The user can change a requirement and get a new revision. If the requested pockets cannot fit, show the dimensional conflict and the smallest change that would resolve it. Leave that choice to the user.

## Decisions and evidence

| Input or decision | What the system may do | When to stop or ask |
|---|---|---|
| User constraints and measured interfaces | Preserve original values, units, tolerances and datums. Link them to named CAD parameters. | Conflicting measurements, missing fit-critical values or a proposed change to a fixed constraint |
| Photos, sketches and descriptions | Identify features, mark uncertain regions and distinguish a style reference from a replica. Work on independent features while blocked. | Missing scale for a required measurement, hidden geometry or ambiguous purpose that changes the design |
| Engineering guidance | Derive candidate limits from applicable, traceable sources. State the operating conditions. | Conflicting or missing evidence for a critical choice |
| Previous prints | Find comparable features in the private library. Cite relevant successes, failures and differences. | Missing context prevents a quantitative recommendation. Continue with general design guidance or propose a test. |
| Free design variables | Choose and test layouts, radii, walls, orientation and process variants within recorded bounds. Explain reversible choices. | A trade-off changes the user's stated objective or a proposed action changes their saved settings |
| Validation | Compare evidence with each requirement. Issue a partial package when appropriate. | A necessary trial, review or tool is unavailable. Never convert an unknown into a pass. |

Use the [existing architecture](architecture.md). The assistant handles conversation, research and calls to SolidCraft and Bambu tools. Local Python code validates records, runs deterministic checks and compares candidates. Keep the offline path usable with saved evidence. Preserve the existing schema 2 fit plan and one revision and plate per job.

### Proposed private records

| Record | Contents | Used by |
|---|---|---|
| `brief.md` and `requirements.json` | Stable requirement ID, value or range, unit, datum, tolerance, source, confidence, hard constraint or preference, verification method and open question | Intake, design, tests and final explanation |
| `sources.json` | Claim ID, document and locator, edition or access date, applicable conditions, units, uncertainty and affected requirement IDs | Research, material and load decisions |
| `history-matches.json` | Search criteria, historical record IDs and versions, matched and excluded examples, supporting observations, limitations and decision affected | Reproduce the recommendation even after the library changes |
| `candidates.json` | Design family, parameter bounds, locked inputs, objective order, candidate job names, alternatives and reasons for rejection | Strategy, iteration and ranking |
| `decisions.jsonl` | Per-attempt input hashes, parent revision, failed check, proposed change, expected effect, actual result and stop reason | Reproduction, debugging and invalidation |
| `report.md` and existing `review.json` | Requirement-by-requirement results, relative evidence paths, outstanding trials and reviewer decisions | Delivery and follow-up |

Keep the candidate index in a private summary job. Each printable candidate owns its files and review evidence. Copy required evidence into the selected job with provenance. Do not rely on paths outside that job to satisfy a review. Generate the readable brief from the same facts and detect conflicting manual edits before proceeding.

## 9. Intelligent requirements discovery

**Critical · Phase A.** Begin with the existing brief and the [interface procedure](engineering-v1.md).

1. Accept text alone, photos alone or both. Identify purpose, users, environment, loads, interfaces, clearances, access, appearance, available equipment and success criteria. Record which details actually matter for this part.
2. Classify each input as user-specified, measured, published, derived, estimated or unknown. Keep original units alongside normalized values. Connect each critical feature to its datum, source and intended check. Treat a design choice as a choice.
3. Rank open questions by the decision they unlock. Check supplied information before asking. Always show a lettered picture with a plain-language key before asking for measurements. Use numbered groups with a table under each picture. Keep letters stable and end with one blank reply template for missing sizes. Resume from the saved brief after answers arrive.

**Acceptance.** A complete text brief proceeds without repeat questions. An unscaled faceplate photo prompts for mounting centers, shaft diameters, rear clearance and a straight-on view with a scale in the feature plane. A style-only photo needs no scale. Conflicting dimensions stay visible and block only dependent work.

## 10. Engineering knowledge and verified reference retrieval

**Critical · Phase A.** Use the named requirements from 9 to decide what to research.

1. Build a list of claims that need evidence. Consult SolidCraft modeling guidance and the applicable Bambu design, slicing, fit, flexure and after-slice guidance. For purchased parts, material properties and machine limits, find the relevant manufacturer drawings, data sheets or applicable standards.
2. Match exact product, revision, material grade, nozzle, orientation and test conditions as relevant. Record the source section, value, units and limits of applicability. Preserve the calculation linking a source value to a CAD or process decision.
3. Check conflicting advice against the actual use case. Retain both sources and explain the choice or request a measurement. Recheck affected claims when a source changes. Keep private designs, photos and identifiers out of external searches. Offline runs label unverified or outdated claims.

**Acceptance.** Replay saved references with a wrong product revision, incompatible test orientation, conflicting dimensions and a missing source. Each invalid claim must be excluded from dependent decisions. A reviewer can trace an accepted clearance back to the exact drawing and calculation.

## 11. Automatic design strategy selection

**Critical · Phase B.** Use 9, 10 and the initial patterns from 17. Start with the current brief even when no history exists. Check every candidate against the current brief.

1. Separate hard constraints from preferences. Generate materially different feasible approaches where possible, such as a single tray or removable dividers. For each, list the build steps, free parameters, assembly burden, expected failure modes and tests needed.
2. Reject incompatible strategies early using envelope, access, fit and process limits. Prefer the user's objective among remaining options. If no preference distinguishes them, explain a reversible choice such as fewer parts. Ask only when the trade-off changes intended use.
3. Send a parameterized design and verification plan to SolidCraft. Preserve rejected alternatives so later evidence can reopen a choice.

**Acceptance.** Require removable dividers in one brief and make them optional in another. A one-piece fixed tray cannot win the first. An impossible envelope produces a dimensional explanation. A single viable design needs no invented competitor.

## 12. Autonomous design, verification and redesign

**Critical · Phase B, extended through E.** Start with one reproducible design correction. Use the existing [organizer](../examples/organizer/brief.md), `dtp/cad.py`, `dtp/mesh.py` and `workflow.py`.

1. Freeze fixed inputs and define allowed changes, maximum attempts and a time or slicing budget. Check the active document path before each edit batch. Build on a separate revision, measure after each feature, vary and restore critical parameters on a copy, and compare the export independently.
2. For each failed requirement, identify the responsible parameters. Classify the cause as a design defect, missing input, tool failure or infeasible requirement. Only a design defect triggers an automatic geometry change. Log a predicted effect and rerun every affected check, including previously passing interfaces.
3. Compare candidates with identical evaluation rules. Preserve the best feasible revision. Stop on success, missing evidence, repeated states, no improvement or budget exhaustion. Never weaken a requirement, change a tolerance or reuse a stale slice to get a pass.
4. As manufacturing checks arrive, use 1–5 to feed missing paths, weak geometry and orientation problems back into the next revision. Use 6 and 7 for interface cases. A tool outage preserves prior work and resumes from the last verified stage.

**Acceptance.** Seed an organizer with an undersized center pocket and enough spare space in its neighbors. Restore the required width while preserving the envelope, other minimums and wall constraints. Independently remeasure the resulting CAD and mesh. Repeat with no spare space, an oscillating correction and an interrupted build. Each must stop with an accurate reason and leave original files unchanged.

## 13. Tolerance and dimensional stack analysis

**Critical · Phase D.** Extend the interface records in `dtp/fit.py` before automating mating parts.

1. Model each joint's datum chain, dimensional limits, alignment error, engagement and motion. Distinguish radial, diametral and per-side gaps. Keep measured process bias separate from specified tolerance. Detect shared dimensions so the same uncertainty is counted once.
2. Start with worst-case intervals for simple linear stacks, pins, bores and slots. Calculate extrema and the contributors consuming clearance. Check insertion, intermediate travel and end positions. Flag unsupported dependencies and complex motion for further review.
3. Compare against the intended fit class, including deliberate interference. Where uncertainty changes the verdict, request a targeted measurement or generate a labeled 1:1 coupon with 6. Preserve the physical trial requirement for assemblies.

**Acceptance.** A 6.00 ±0.05 mm pin in a 6.20 ±0.05 mm bore yields 0.10–0.30 mm diametral clearance and 0.05–0.15 mm concentric radial clearance. Test a reversed sign, shared datum, intended press fit and interference only at mid-travel. A positive nominal gap alone cannot clear the joint.

## 14. Material selection

**High · Phase C.** Combine service requirements from 9, references from 10 and available presets from 2.

1. Filter candidates for the stated temperature range, exposure, sustained loading, impact, flexibility, appearance and other relevant needs. Track material grade, conditioning, print direction and evidence quality. Keep untested properties unknown.
2. Independently check the exact machine, nozzle, build surface, filament preset and effective process limits. Distinguish an available spool from a suitable material. Report any preparation and storage requirements supported by the source.
3. Compare compatible options with reasons for rejection, remaining tests and availability. Keep the chosen material and overrides in the job snapshot. Recheck fit, loads and slice evidence when it changes.

**Acceptance.** A loaded filament that fails a stated service limit is rejected. An appropriate material without an exact preset remains a candidate for later setup. A generic material family cannot satisfy a grade-specific requirement. No compatible choice produces a clear blocker.

## 15. Mechanical load and strength analysis

**High · Phase E.** Start with simple, non-critical static load cases on the [bracket](../examples/bracket/brief.md). Require applicable evidence from 10 and 14.

1. Define forces, directions, lever arms, restraints, load duration, allowable deflection and failure criteria. Mark missing values explicitly. Draw the load path and identify weak sections, fasteners, root geometry and layer orientation.
2. For supported geometries, compare calculated reactions, bending stress and deflection with independently checked analytical examples. Report units, assumptions, sensitivity and uncertainties. Use printed material data applicable to the process and direction before comparing a result to an allowable.
3. Require a suitable physical test for a performance claim. Escalate unsupported contact, fatigue, creep, dynamic or safety-critical cases for qualified review. Add simulation only after benchmarking boundary conditions, convergence and agreement with known cases.

**Acceptance.** Match a reference cantilever calculation within a declared numeric tolerance. Doubling a load in the linear fixture doubles calculated stress and deflection. Reject missing restraints, wrong units and incompatible material data. A request to make a bracket stronger needs a defined baseline and load case before any improvement claim.

## 16. Multi-objective design and slicing optimization

**High · Phase E.** Extend the [controlled Studio experiments](experiments.md) after 1–5 and 12 provide checks for the candidate type.

1. Declare the search space, fixed settings, objectives and budget. Vary only authorized geometry and supported combinations of material, orientation, layer height, widths, shells, infill and supports. Use inexpensive geometry checks to discard impossible variants before slicing.
2. Give each surviving variant its own editable project and distinct slice. Confirm settings, transformations and selected plate. Compare actual toolpaths, warnings, estimated mass and time. Run fit and mechanical checks where relevant. Report limits of the current single-object gauge reader for unsupported geometry.
3. Exclude failed candidates and keep incomplete candidates provisional. Show the alternatives for which no other option improves every objective without a trade-off. Recommend the best tested feasible candidate under the user's priorities. Report search coverage, ties and sensitivity to priorities.

**Acceptance.** A lighter slice missing a required wall always loses. Switching the objective between time and material changes the winner on a constructed trade-off. Replaying saved slices reproduces the ranking. Detect a changed control, duplicate candidate and exhausted budget. If no candidate qualifies, show the blockers.

## 17. Parametric library of proven design patterns

**High · Phase B.** Begin with the existing organizer commands. Add pin-and-bore, faceplate and bracket families as their tests mature.

1. Package each pattern with a version, intended uses, exclusions, parameters, datums, constraints, construction stages, expected measurements and regression fixtures. Specify the supported range and relationships among parameters. Keep the original template immutable.
2. Instantiate a new working copy with values linked to the brief. Measure topology, critical features and exported bodies. Run boundary values and reversible parameter sweeps. Reject unsupported inputs or choose another strategy through 11.
3. Track evidence separately for CAD rebuild, mesh checks, slicing and physical trials. A successful print validates only the recorded conditions. Reuse shared patterns only after sanitization and explicit selection. Keep private adaptations local.

**Acceptance.** Rebuild the bundled organizer and two valid size variants. Reject a pocket crossing the base and an out-of-range parameter. A pattern with only CAD evidence must remain visibly untested in print. Updating the library leaves earlier job revisions reproducible.

## 18. Design confidence and uncertainty reporting

**High · Phase A.** Introduce with 9 so every later capability can explain its decisions.

1. Map each requirement to evidence, method, tolerance, uncertainty, status, scope and next action. Distinguish measured inputs, calculations, estimates, digital checks and physical trials. Use the existing pending, fail and pass review vocabulary. Keep confidence in a source separate from whether a requirement is satisfied.
2. Give the user a short decision summary followed by a traceable table. Lead with unresolved issues that could change fit, safety, function or printability. For each, say what would resolve it. Avoid a combined confidence percentage that hides a critical unknown.
3. Track dependencies. Changing a photo datum reopens affected dimensions and downstream designs. Changing a preset reopens process, slice and relevant trial checks. Preserve independent evidence and the original revision.

**Acceptance.** A digitally correct assembly with an untested fit remains pending. A confirmed collision appears as a failure even if all other checks pass. A changed slice invalidates old layer images. Each claim links to evidence or names the missing input.

## 19. Cost and print-time optimization

**Medium · Phase E.** Add to 16 once the evaluation records include comparable plate estimates.

1. Read time and filament mass from each verified slice. Separate model, support, brim and purge only where the data permits. Sum one consistent total per plate and avoid counting waste twice.
2. Calculate material cost as grams divided by 1,000 times price per kilogram for each filament. Include currency, source and date. Add machine time, energy, finishing or reprint allowances only with explicit rates and assumptions. Show cost per usable part and batch where quantities are known.
3. Compare feasible options by deadline and budget. Report the incremental cost of time saved. Keep slicer predictions separate from recorded durations and actual spending. Missing prices still allow comparison by mass and time.

**Acceptance.** At €20/kg, a 50 g plate costs €1 in material. A two-part plate with equal allocations costs €0.50 per part before extras. Test mixed prices, missing rates, excess purge, conflicting time estimates and a cheap variant that violates a required dimension.

## 20. Learning from successful and failed designs

**Medium · Phase F.** Use comparable observations from 8. Test whether suggestions based on that history improve new prints.

1. Link trial results to the design family, revision, feature, dimensions, material, orientation, process snapshot and inspection record. Include failed prints, rejected fits, root cause when known and corrective action. Distinguish repeated measurements of one part from independent prints.
2. Retrieve relevant examples using the current job context. Show sample counts, signed deviations, spread, exclusions and conflicting outcomes. Separate observed association from a tested cause. Sparse evidence should produce a proposed experiment.
3. Compare a proposed adjustment with a baseline on a fresh, held-out trial. Record whether it helped and any regression elsewhere. Retire advice contradicted by later results. Keep recommendations reversible and local. Never silently rewrite a preset, template or user measurement.

**Acceptance.** A failed horizontal bore trial cannot change a vertical bore recommendation without supporting evidence. Several readings of one print count as one trial. A new measurement that contradicts a suggested offset triggers reassessment. Replaying history produces the same advice and leaves original records intact.

## 21. Historical print library and knowledge import

**Backlog · optional.** Make previous prints useful from the first brief. Users can bring work from any CAD package, slicer or design service, even when only a photo and a description survive. A prior project in this system is optional.

### Import selected work

1. Let users choose individual files, a batch or a manual entry. Preview proposed groupings by design, revision, plate and physical print. Ask about ambiguous associations before combining records. A single design may have several slices and many print attempts.
2. Keep selected originals in private import folders under `jobs/` and a searchable SQLite index under `local/`. Record source hashes, reader version, units and provenance per field. Preserve original bytes. Read files as data only. Keep an import separate from printable jobs and active presets.
3. Begin with manual entries, photos, measurements and standard exports. Add format readers incrementally. Report exactly what each reader recovered and what it skipped. For unsupported native formats, accept a neutral export or a manual summary without requiring the original software.

| Input | Useful evidence | What remains unknown |
|---|---|---|
| Editable or sliced 3MF | Objects, transforms, plate assignments and available process settings per supported dialect | Which revision actually printed and whether it succeeded |
| G-code or embedded toolpaths | Supported moves, layers, annotations, estimated time and material when present | Actual deposition, measured dimensions and unrecorded settings |
| STL or STEP | Geometry, interfaces and dimensions where units and reader coverage are established | Original print orientation, process and physical outcome |
| Photos and user notes | Reported fit, function, finish, durability, failures and corrective changes | Absolute dimensions without scale and unobserved performance |
| Measurements or CSV | Nominal and measured values, units, instrument, repeatability and signed error | Missing trial identity, process or test conditions |

### Establish what worked

Ask what the part had to do, what worked or failed and which settings were actually used. Allow partial answers. Track outcomes per criterion, so an enclosure can have a good finish and a failed lid fit. Keep file-derived settings, user recollections, observed results and instrument measurements distinct. Leave missing historical fields unknown. Never fill them from today's profile.

Deduplicate artifacts by hash and observations by trial identity. Reimporting a renamed archive adds no independent trial. Two confirmed prints of the same G-code count separately. Preserve conflicting reports and corrections with their sources. Allow users to exclude or correct a record, refresh the index and flag affected recommendations for review.

### Use history in a new design

1. Search by function, feature type, dimensions, fit goal and outcome at intake. Show relevant design ideas even when settings differ. For process or dimensional advice, compare machine, nozzle, material grade, orientation, relevant process settings and environment. Explain missing or incompatible fields.
2. Show successful and failed trials, independent print counts, observed spread and why each example applies. Cite the source records in the new job. If history is sparse, contradictory or absent, continue with 10 and propose a targeted test where useful.
3. Offer the best-supported starting geometry or settings to 11, 13, 14 and 16. Recheck against current constraints, presets and slices. Imported successes alone cannot pass a new fit review, authorize a print or create a validated parametric pattern. Feed later physical trials back through 8 and 20.

**Example.** A user needs a sliding enclosure lid. Five old projects look similar. Two have matching measured rail gaps and slid freely, one matching lid jammed, one used a different orientation and one has only a photo. Report the two successes and the failure together. Use their dimensions to choose coupon offsets, explain the exclusions and leave the new fit pending.

**Acceptance.** Import the five cases above without an existing workflow job. Retrieve the three comparable outcomes and explain both exclusions. Repeat the import with renamed files, then add a second confirmed print of one slice. Only the new trial increases the count. Test a file-only import, conflicting notes, an unsupported dialect and a correction. With an empty library, the original brief still works. No import changes a preset, sends printer commands or marks a review passed.

## Delivery package

For each selected revision, provide the design rationale, editable native CAD, STEP, per-body STL, matched reference views and measurement reports as available. With a verified process, include the editable Studio project, separate sliced 3MF, digest, settings, targeted layer images, warnings, estimated time and mass. Show physical trial evidence separately. List anything missing and its impact.

Use the [engineering procedure](engineering-v1.md) and `workflow.py check` for the existing review. Report incomplete checks even when the candidate ranks first. Stop at delivery. Dispatch requires explicit approval for that revision, plate, material and printer. Monitoring requires a separate request.

## Pilot and success measures

**Current implementation focus.** Begin with a cold-start [design study](studies.md). Feed the organizer pattern from the brief, correct the pocket failure from 12 and inspect the [actual slice](layers.md). Use synthetic or sanitized fixtures in offline CI and separately verify live SolidCraft and Studio output. Historical import is deferred.

| Pilot | Expected result | Deliberate failure |
|---|---|---|
| Imported enclosure history | Retrieve the matching trials from another workflow and propose a coupon range with traceable evidence | Duplicate files, a mismatched orientation and a photo-only record must not inflate the measured sample |
| Text-only organizer | Build, revise and remeasure without manual CAD edits | Impossible envelope must produce a conflict report |
| Photo-only faceplate | Request just the missing scale and interface data, resume after measurement and generate the coupon | Shifted hole or hidden rear clearance must remain visible as an issue |
| Bracket with photos and description | Compare feasible strategies, material evidence, load screening and actual slices | Missing load case blocks a strength claim. A cheaper invalid candidate loses. |

For each family, reserve unseen variations for evaluation. Compare with a designer working from the same brief, equipment, acceptance criteria and access to measurements. Use independent review of the outputs and record all attempts, including abandoned jobs and manual rescues.

| Measure | How to evaluate it |
|---|---|
| Paid design work | Record designer minutes for modeling, corrections and specialist review per accepted design. Report user time separately so transferred work stays visible. |
| Autonomy | Count jobs accepted without expert CAD edits out of all attempted jobs. Report justified stops separately from successful designs. |
| Quality and fit | Check all critical requirements independently. Report first-print fit, reprints, wasted material and unresolved physical tests with denominators. |
| Decision quality | Count unsupported critical assumptions, missed blockers, false passes and redundant questions. Test that corrected inputs reopen affected checks. |
| Total cost and turnaround | Compare paid time, user effort, material, failed prints and elapsed time to an accepted result. Identify estimated values and missing costs. |

Before each pilot, set acceptance tolerances and the target reduction in paid time with the owner. Require zero false passes or invented critical inputs in the negative fixtures. Expand a part family only when independent checks show quality is maintained and designer time falls. Publish results by family and sample size. Keep claims about savings provisional until measured.
