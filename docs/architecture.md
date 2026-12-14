# Architecture and trust boundaries

![Design, verification and revision loop](architecture.svg)

Codex or Claude coordinates two external MCP servers. Python is an offline evidence layer with no print transport. The checkout contains the operating procedure, skills, tests and engineering guidance. The daily workspace has no Git metadata. Each jobs/NAME directory owns one plate and revision. The private local/ directory holds machine configuration and calibration history. Never include a raw status response, access code, serial or host in a report.

For a declared snap interface, the design and final checks share the section and travel checks in `dtp.fit`. A mesh digest ties the record to the reviewed STL. The reviewer supplies the measured sections, checks the measurement planes and assesses bending and material. A failed trial holds that revision. See [snap interfaces](reference.md#snap-interfaces).

The [force and orientation review](mechanics.md) in `dtp.mechanics` is one function behind `workflow.py preflight`, `design` and `check`, the `dtp_review` client tool and the standalone preflight. The record lives in review.json at schema 3. It carries loads, local tensile axes, compared poses, the selected pose, printed objects, material and process binding and physical trials. Preflight needs no mesh. Design binds mesh digests, sections and snap travel. Check reads each object's rotation from the sliced archive and compares it with the selected pose. Tension across layers at a critical feature holds a full part until a matching physical trial passes. Geometric clearance and elastic capacity are reported separately. A recorded failure invalidates approval of that revision and is stored in the private history by design lineage. Later jobs in the lineage must compare against it.

| Producer | Output | Consumer and invariant |
|---|---|---|
| Force and orientation record | Loads, tensile axes, pose table and load diagram bound to the record digest | Reviewer selects a pose or marks the design exploratory. No pose is chosen automatically and no risk is averaged |
| Brief and references | Numbered pictures with letter tables and one reply template. Answers are mapped to a feature table with datum, units, tolerance, source and confidence | Designer distinguishes measured inputs from derived values and estimates |
| Replacement clip brief | Original tooth width and thickness at the root and hook, with measurement locations | Compare corresponding exported sections before slicing. Track fracture observations separately |
| SolidCraft | Native copy, measured solids, topology and views, STEP, per-body STL | Independent verifier compares in the same orientation and declared mm. Unknown geometry stays pending |
| Geometry screen | Horizontal undersides by height, wall checks, proposals and optional earlier STL snapshot | Each decision references evidence. The design and final checks verify the screen digest, findings and mesh identity |
| Studio and Bambu MCP | Editable project, separate sliced archive, settings, warnings, selected plate metadata | Inspector and reviewer use the exact sliced bytes |
| Reviewer | review.json, relative reports, screenshots and digest | workflow.py check tests bookkeeping only. Manual review still owns interpretation |
| Sliced plate | Per-object rotation, overrides, material and process names | Each object's layer normal must match its selected pose. Unknown transforms stay pending |
| Operator | Approved trial observations | Local database records context and signed deviation. No automatic changes to presets |

## Integration boundaries

Read-only job lookup checks the daily root and current root without redirecting job writes. The Studio preflight reports executable and session restrictions without starting the app. A successful preflight leaves actual export unverified.

The shared resolver in `dtp.integrations` locates the CAD CLI, Studio executable, preset catalogue and preview interpreter. The client owns MCP sessions. The Studio launcher owns the graphics guard. Only the separate Bambu server can communicate with the printer. The [Windows checkout tests](windows.md) exercise offline commands independently of desktop setup.

The [Orca reader](orcaslicer.md) consumes saved archives and returns pending evidence. It reuses narrow geometry and linear motion checks only after selecting the expected archive layout. Producer identity, missing support and open questions travel with the report. Bambu Studio remains the default. No saved export grants permission to use a live tool.

## Offline studies and interaction

The design study combines extracted dimensions with required features, exclusions, interfaces and permitted choices. It retains them on resume and filters candidates before ranking. A separate set of 16 phrasing tests exercises the same planner. Calibration advice compares median signed errors from explicitly matched physical jobs. Only a fresh coupon can test that recommendation.

The [offline tools](offline.md) work from sanitized inputs. A known planar rectangle maps pixel annotations to estimated dimensions. CAD sections project back into the reference for comparison. Parametric studies keep each body in a separate job. Assembly checks read exported sections and keep measured fit separate. Engineering calculations compare signed tolerance extremes, cantilever estimates and costs. Archived process comparisons require matching mesh, placement, machine, material and Studio version. The 60-case benchmark uses the same planning, building and tray analysis code as ordinary jobs.

The agent instructions and MCP initialization request native choices at decision points and handoffs. The host renders them. The agent flags risks in printing, installation and use before design decisions and waits without a deadline for an answer or dismissal before ending the turn. Only independent authorized work can continue while a choice is pending. The bridge supplies instructions and cannot control the lifetime of the host UI. Acknowledgments continue previously agreed work only. The drying planner reads a four-slot snapshot and optional local recipes. It reports blockers and never starts hardware. A job's optional ams2.json becomes a hashed input to layer review. macOS Studio exports stop before process creation under Codex seatbelt. Existing archive analysis is independent of Studio launch.

## Plate planning

A physical plate can contain multiple compatible parts. Keep single-object studies as analysis inputs. Compare shared and separate runs including startup, handling, waste and failure risk. For a shared run, record the source hashes and verify every transform, spacing and toolpath on the final plate. Where the automated reader cannot register multiple objects, inspect them in Studio. Approval applies only to the reviewed combined archive.

The mixed plate workflow selects a common process and promotes compatible differences to object metadata. It validates each object in the editable and sliced archives and groups paths by object before measuring layer increments. Review binds plate.json to the slice digest, placement plan, meshes, project, sampled viewer, Studio results and log. Wall crossings are local samples. Support, brim, hidden overrides and ambiguous paths require manual handling. The stricter guide workflow remains separate.

## Experiment evidence

A summary job references distinct plate jobs. The studio module checks template geometry, presets, embedded G-code and inspection digests. The toolpaths module parses modal extrusion moves. The experiment module compares layer sections and actual crossings and writes a report with annotated images. The summary cannot authorize a plate. Replaying a study reads existing evidence into a fresh summary without invoking Studio.

## Correction from sliced paths

For a verified standalone tray, [dtp_repair](repair.md) checks the source mesh against a trusted Studio project. It reads a bound slice or slices a private copy. Saved Studio results are checked before retries and hashed in new divider reports. A missing result leaves a warning. A [comparison job](organizer.md) recomputes the original paths without reslicing. Missing divider paths can trigger a SolidCraft rebuild with larger internal walls. The loop replaces the mesh in a new project, keeps placement and settings fixed and checks every pocket layer again. Unsupported geometry or changed settings stop the loop. A recovered path still requires inspection and physical review.

The [guide trial](slot.md) consumes a matched blade and guide pair. A measured baseline drives three separate guide revisions. Each keeps its own CAD and slice. A plate command combines reviewed guides into one editable project and one slice in a new job. It compares every guide's position, object identity and paths with its single slice. Both correction loops resolve inherited system profiles and included templates, then compare the bed polygon and machine program hashes. The slot result records commanded gaps. Physical retention remains a separate observation.

Layer reports retain the raw bed-face comparison alongside an optional compensated rectangular reference. The terminal command window is checked against the embedded project end program. Neither diagnostic authorizes dispatch.

## Invalidation

A changed datum, model or export requires new downstream measurement, slice and review. A changed profile or orientation requires new slicing and layer inspection. A changed load, pose or feature makes the saved pose table stale. A changed mesh, pose, material, process or slice invalidates physical evidence that depended on it. A changed plate or revision starts a new job. Preserve prior reports and recalculate digests only after review. Evidence is local and editable, not a signature. Do not equate an executable on disk with an active MCP connection.

## Failure handling

Keep pending or failed results with reasons. A missing preset stops slicing. A missing image stops visual approval. Never infer extrusion from progress counters. An authorized monitoring session records visual uncertainty when the bed is obscured. It cannot pause, cancel or start another job implicitly.

## Client adapters

Codex and Claude Code can run the Python utilities in the daily workspace. Claude Code imports AGENTS.md through CLAUDE.md. The optional design-to-print stdio MCP offers the same review gate as the command line, the force and orientation tools, fixed demos, the shared guide, a redacted doctor, [geometry checks](screen.md), [correction studies](improve.md), a job-specific section comparison and controlled [Studio experiments](experiments.md). These tools cannot dispatch a print. This small adapter lets a desktop client without shell access use the repository. The separate SolidCraft and Bambu servers retain their own permissions and capabilities.

The optional Bambu launcher reads private LAN settings only when starting the vendor server, checks file permissions and compares the saved model to the active profile. It passes settings through the child process environment. Never share local/, jobs/ or generated client configuration. The setup wizard writes only missing entries and leaves existing server definitions unchanged.

An optional monotonic-to-concentric trial keeps a failed tray bottom and its gap evidence, clones the verified geometry and repeats the checks in a fresh plate job. The viewer projects selected commanded lines in a local HTML file. The report retains the original bed comparison, residual gap locations and categorized Studio log line numbers. Unexpected commands and matched end-program warnings still need review.
