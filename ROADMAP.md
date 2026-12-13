# Roadmap

**You bring the idea.**<br>
Your AI assistant brings the expertise of a product designer, a mechanical designer and a 3D printing specialist.

## Offline coverage

The [offline pilot](docs/offline.md) includes a 60-case intake benchmark with optional native builds and Studio tray trials, annotated planar measurements, six additional synthetic pattern families, assembly and load estimates, a sampled path viewer, mixed object processes and a four-slot AMS 2 Pro planner. Next, compare held-out briefs against measured real interfaces and check mixed plates across more Studio versions. Keep physical evidence separate.

## Current priorities

The priorities below set the work order. The phases describe dependencies and demonstrations. A working pilot covers only the cases listed.

| Priority | Capability | Working now | Next acceptance test |
|---|---|---|---|
| P0 | #9 Requirements intake | [Private briefs](docs/studies.md), named dimensions, provenance, reference copies, conflicts and follow-up answers | Check varied phrasing, annotated photo facts and incomplete assemblies against real briefs |
| P0 | #11 Design strategy | Compare tray thicknesses and round or square cup designs by capacity or material. Exclude incompatible options | One guide trial held by feel through ten insertions. Measure dimensions, pull force and wear on the [removable guide coupons](docs/slot.md), then apply the fit to a full organizer |
| P0 | #12 Redesign loop | Rebuild and resume a failed tray opening. [Correct missing divider paths](docs/repair.md) with a fresh CAD revision and slice | Repeat the real Studio recovery across processes and reconcile first-layer compensation and Studio diagnostics |
| P0 | #17 Parametric patterns | Verified tray and desk cup templates with reversible CAD trials | Extend family coverage and test more extremes, then validate representative prints |
| P1 | #1–5 Manufacturing verification | [Plate and layer review](docs/layers.md), Studio system preset matching, exact triangle contacts, sampled thickness, overhangs and path spans | Compare with real Studio previews, rotated placements and support inside a pocket. Resolve custom presets and live observations |
| P1 | #1, #2, #26 OrcaSlicer native MCP | [Compatibility pilot](docs/orcaslicer.md) planned for stable 2.6.0. Bambu Studio remains the default | Reproduce the tray and mixed plate with verified presets, independent path checks and matching previews. Reject stale or substituted evidence |
| P1 | Windows portability | [Native Windows plan](docs/windows.md) drafted. The daily installer targets macOS and offline CI runs on Ubuntu | Run the bundled organizer and 60 intake cases on Windows x64, then replay the same Orca exports on both operating systems |
| P1 | #22–29 Print quality | Conditional guidance, surface and detail regions, support and colour cues, defect hypotheses and matched process comparisons | Verify appearance and grip on paired samples, then test a geometry or process change against the same criteria |
| P2 | #8, #20 Learning | Private observations and job records | Learn from new trials after checking comparable conditions |
| Backlog | #21 Historical imports | Optional future work | Revisit when users need outside print history |

**Next engineering priority.** Check the limits of the new rectangular footprint correction and classified slicer diagnostics on additional projects. A first guide trial found a working clearance by feel on a shared plate. Measure it next. Real Studio slices reproduced missing and recovered tray dividers and a second [clearance correction loop](docs/slot.md). An inverted cup exercised support detection inside a pocket. The offline suite uses synthetic paths and native CAD where available. Continue to hold physical interfaces for fit trials.

## From an idea to an editable, verified design

A person should be able to describe an idea or send photos, answer only questions that affect the outcome, and receive a parametric model with the evidence behind the design and print settings. The system should research applicable guidance, compare alternatives, correct its own design errors and explain any remaining uncertainty.

**First product milestone.** Design a desktop organizer from a short description, with an optional reference photo. Demonstrate that the system can fix a failed design constraint without changing a user dimension. Repeat with an impossible brief and show why the system stops. Then extend the workflow to parts that must fit existing hardware.

The three plans below cover **29 capabilities**. Numbers identify capabilities across both documents. The phases define delivery order. See [current coverage](docs/capabilities.md) for what works today.

| Phase | Capabilities introduced | Demonstration required to advance |
|---|---|---|
| A · Understand the idea | 9 requirements, 10 verified references, 18 confidence reporting | Turn text or photos into a traceable brief. Flag missing or conflicting evidence and continue a saved brief after answers arrive. |
| B · Design and revise | 11 design strategy, 12 redesign loop, 17 parametric patterns, 3 mesh intersections | Build the organizer in SolidCraft from named parameters. Compare alternatives, detect a faulty candidate, revise it and independently remeasure the export. |
| C · Verify manufacturing | 1 G-code visualization, 2 profile synchronization, 4 wall thickness, 5 overhangs and bridges, 14 material selection | Slice a viable candidate with confirmed settings. Catch a reversed bed face, missing thin feature and wrong preset. Return a checked project and layer evidence. |
| D · Resolve real interfaces | 13 tolerance analysis, 6 fit coupons, 7 photo overlays | Reconstruct a measured faceplate. Hold the full part for unresolved dimensions, then validate the interface with a matching physical trial. |
| E · Compare performance and cost | 15 load analysis, 16 design and slicing optimization, 19 cost and time | Compare bracket candidates against a specified load case. Reject infeasible options before comparing print time and cost. Identify necessary physical tests. |
| F · Learn from trials | 8 monitoring and calibration, 20 learning from successes and failures | Replay failed and successful trials, validate a recommendation on a fresh part and measure the change in designer time and reprints. |

**Print quality starts in Phase A.** The first offline [quality planner](docs/quality.md) and comparison tool are available. Apply them to the organizer pilot alongside requirements. The user supplies purpose, constraints and preferences. The assistant chooses the manufacturing approach, explains compromises and tests its choices.

| Capability | Start | Demonstration required to advance |
|---|---|---|
| 22 · FDM knowledge library | A | Trace each consequential choice to applicable guidance or a labelled preference. Detect conflicting or outdated advice. |
| 23 · Cosmetic finish | A | Identify show faces and touch edges. Compare seam, texture and support marks in previews and paired physical samples. |
| 24 · Industrial design | A | Compare silhouette, radius family, reveals and grip against matched views and measured clearances. |
| 25 · Support-aware geometry | B | Revise a trapped support into a printable feature without losing the specified opening. Verify paths and removal access. |
| 26 · Model-specific slicing | C | Compare compatible process variants, reject substitutions and document the chosen settings against actual layers. |
| 27 · Defect diagnosis | C | Distinguish similar symptoms using a print photo and corresponding layer. Test one change and record regressions in F. |
| 28 · Fine detail and colour | B | Preserve enclosed letters and colour boundaries. Compare predicted geometry, actual paths, waste and physical readability. |
| 29 · Quality comparison | A | Reject a prettier invalid option, preserve ties and explain the first decisive trade-off. Bind observations to real revisions and slices in C. |

Start the independent mesh, profile and toolpath work alongside phase A. Define interface tolerances in the brief from day one. Until phase D, restrict the automated demonstration to standalone parts. Run the redesign loop again as each new check becomes available.

- [Autonomous design plan, capabilities 9–21](docs/autonomous-design.md) covers decisions, evidence, implementation steps and tests.
- [Engineering verification plan, capabilities 1–8](docs/engineering-plan.md) covers geometry, slicing, coupons, photo comparison and monitoring.
- [Pilot and success measures](docs/autonomous-design.md#pilot-and-success-measures) define how to evaluate the reduction in paid design work.

Keep a reviewable private job for each revision and plate. Deliver partial results with blockers when evidence runs out. Physical validation, monitoring and dispatch remain separate decisions. No milestone grants dispatch permission.

**Phase B pilot.** The [organizer revision loop](docs/redesign.md) now measures and corrects symmetric rectangular pocket widths. A fixed envelope conflict stops before CAD. A second family covers standalone desk cups. A measured tray checkpoint can resume in a fresh study. Automatic slice feedback covers missing tray dividers and the demonstration guide joint. General CAD repair remains open.

**Manufacturing pilot.** The [geometry screen](docs/screen.md) adds sampled wall distances, overhang maps, orientation comparison and structural review cues across standalone meshes. The [correction study](docs/improve.md) verifies rigid reorientation and compares editable root treatments on a bracket fixture. Bounded exact self-intersection checks and selected layer span estimates are available. Load cases, real bridge validation and physical tests remain open.

## Phase C rollout

1. **Before 2.6.0** prepare the [Studio reference cases and rejection tests](docs/orcaslicer.md#reference-cases). Start [Windows offline verification](docs/windows.md#first-windows-test) independently of the release.
2. **At stable release** verify the shipped MCP tools, then run each case in an isolated Orca project. Qualify slice export, independent review and mixed plates separately for each platform. Keep Studio available throughout.
3. **After the pilot** publish the tested versions, limitations and supported combinations. Only then consider process comparison and bounded reslicing. Revisit the default slicer and printer integration separately.

## Existing milestones

| Milestone | Work and exit test | State |
|---|---|---|
| 0 Inventory | Read baseline, run original suite, inspect reference sources and licenses, probe connected tools without writes to hardware | [Audit](docs/audit.md) |
| 1 Local foundation | Idempotent setup, redacted doctor, local skills and CI. A blank checkout runs offline, preserves edits on repeat and reports missing hardware | First increment |
| 2 Independent checks | Compare binary STL bounds and volume against named CAD body, check winding and components. Reject corrupt and stale slice evidence. Run real copy plus negative fixtures | First increment, limited coverage |
| 3 Geometry and fit | Record datums, tolerances and provenance per feature. Compare cylinder axes to physical measurements. Add STEP round trip, section checks, intersection tests and mechanism sweep. Fail on known collisions and detached features | Open |
| 4 Studio handoff | Resolve installed machine, nozzle, plate, process, filament and AMS slots. Save editable project and distinct sliced file. Reopen both, compare transforms, objects and settings, fail on substitution | Open |
| 5 Layer review | Match inspector digest and plate to review. Store top and underside plus targeted Studio layer screenshots. Exercise multi-plate, unsupported start, seam, purge and missing roof fixtures. Human reviews each finding | Open |
| 6 Learning | Query comparable local trials, expose sample counts and uncertainty. Compare nominal and printed coupons across orientations. Keep trials separate from recommendations | Manual records available, import and analysis open |
| 7 Release | Repeat on clean Mac and second user profile, run hosted CI and review redistribution rights. Publish only deliberately sanitized examples | Open |

## Acceptance sequence

1. Preserve original bytes, create a private revision and open only its copy. Record tool versions. Capture nominal body count, dimensions, topology, parameter trial and restored measurements. Reject unexpected scope changes.
2. Select the intended printable bodies explicitly. Compare independent mesh results with CAD and matched photo views. Separate cosmetic references from moving hardware. Stop at unmeasured interfaces and report missing inputs.
3. With confirmed presets only, run offline slicing and inspect the actual selected plate. Archive evidence, estimates, warnings and limitations. A changed input invalidates downstream evidence.
4. Deliver the report even if incomplete. Physical trials, dispatch and monitoring require separate decisions. Re-run the regression suite on each increment. Never put the real assembly into CI.

See [architecture](docs/architecture.md), [capabilities](docs/capabilities.md) and [dependency decisions](docs/audit.md).

## Regression priorities after field reports

Face-count changes during reversible trials and missing interface observations now have offline checks. Next add measured joint-gap response and explicit intended-overlap fixtures, then print-face persistence and first-layer orientation tests. Include a reversed part, a support entering an internal pocket and a mismatched loaded filament. Keep live printer mode and MCP scratch permissions separate from executable discovery. Network and dispatch tests remain outside offline CI.
