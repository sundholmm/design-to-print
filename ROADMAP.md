# Roadmap

## From an idea to an editable, verified design

A person should be able to describe an idea or send photos, answer only questions that affect the outcome, and receive a parametric model with the evidence behind the design and print settings. The system should research applicable guidance, compare alternatives, correct its own design errors and explain any remaining uncertainty.

**First product milestone.** Design a desktop organizer from a short description, with an optional reference photo. Demonstrate that the system can fix a failed design constraint without changing a user dimension. Repeat with an impossible brief and show why the system stops. Then extend the workflow to parts that must fit existing hardware.

The three plans below cover **29 capabilities**. Numbers identify capabilities across both documents. The phases define delivery order. See [current coverage](docs/capabilities.md) for what works today.

| Phase | Capabilities introduced | Demonstration required to advance |
|---|---|---|
| A · Understand the idea | 9 requirements, 10 verified references, 18 confidence reporting, [21 historical print library](docs/autonomous-design.md#21-historical-print-library-and-knowledge-import) | Turn text or photos into a traceable brief. Import a print made in another workflow, explain what carries over and flag conflicting or missing evidence. |
| B · Design and revise | 11 design strategy, 12 redesign loop, 17 parametric patterns, 3 mesh intersections | Build the organizer in SolidCraft from named parameters. Compare alternatives, detect a faulty candidate, revise it and independently remeasure the export. |
| C · Verify manufacturing | 1 G-code visualization, 2 profile synchronization, 4 wall thickness, 5 overhangs and bridges, 14 material selection | Slice a viable candidate with confirmed settings. Catch a reversed bed face, missing thin feature and wrong preset. Return a checked project and layer evidence. |
| D · Resolve real interfaces | 13 tolerance analysis, 6 fit coupons, 7 photo overlays | Reconstruct a measured faceplate. Hold the full part for unresolved dimensions, then validate the interface with a matching physical trial. |
| E · Compare performance and cost | 15 load analysis, 16 design and slicing optimization, 19 cost and time | Compare bracket candidates against a specified load case. Reject infeasible options before comparing print time and cost. Identify necessary physical tests. |
| F · Learn from trials | 8 monitoring and calibration, 20 learning from successes and failures | Replay failed and successful trials, validate a recommendation on a fresh part and measure the change in designer time and reprints. |

**Print quality starts in Phase A.** The first offline [quality planner](docs/quality.md) and comparison tool are available. Apply them to the organizer pilot alongside requirements and history. The user supplies purpose, constraints and preferences. The assistant chooses the manufacturing approach, explains compromises and tests its choices.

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

**Next development increment.** Build the private historical print library alongside requirements intake. Let users bring successful prints and failures from any design workflow into their first recommendation. Phase A retrieves comparable examples and explains their limits. Phase F tests whether suggested changes improve fresh prints.

Start the independent mesh, profile and toolpath work alongside phase A. Define interface tolerances in the brief from day one. Until phase D, restrict the automated demonstration to standalone parts. Run the redesign loop again as each new check becomes available.

- [Autonomous design plan, capabilities 9–21](docs/autonomous-design.md) covers decisions, evidence, implementation steps and tests.
- [Engineering verification plan, capabilities 1–8](docs/engineering-plan.md) covers geometry, slicing, coupons, photo comparison and monitoring.
- [Pilot and success measures](docs/autonomous-design.md#pilot-and-success-measures) define how to evaluate the reduction in paid design work.

Keep a reviewable private job for each revision and plate. Deliver partial results with blockers when evidence runs out. Physical validation, monitoring and dispatch remain separate decisions. No milestone grants dispatch permission.

**Phase B pilot.** The [organizer revision loop](docs/redesign.md) now measures and corrects symmetric rectangular pocket widths. A fixed envelope conflict stops before CAD. General strategy selection, additional pattern families, manufacturing feedback and automatic resumption remain open.

**Manufacturing pilot.** The [geometry screen](docs/screen.md) adds sampled wall distances, overhang maps, orientation comparison and structural review cues across standalone meshes. The [correction study](docs/improve.md) verifies rigid reorientation and compares editable root treatments on a bracket fixture. Self-intersection checks, actual layer support and bridge evidence, load cases and physical tests remain open.

## Existing milestones

| Milestone | Work and exit test | State |
|---|---|---|
| 0 Inventory | Read baseline, run original suite, inspect reference sources and licenses, probe connected tools without writes to hardware | [Audit](docs/audit.md) |
| 1 Local foundation | Idempotent setup, redacted doctor, local skills and CI. A blank checkout runs offline, preserves edits on repeat and reports missing hardware | First increment |
| 2 Independent checks | Compare binary STL bounds and volume against named CAD body, check winding and components. Reject corrupt and stale slice evidence. Run real copy plus negative fixtures | First increment, limited coverage |
| 3 Geometry and fit | Record datums, tolerances and provenance per feature. Compare cylinder axes to physical measurements. Add STEP round trip, section checks, intersection tests and mechanism sweep. Fail on known collisions and detached features | Open |
| 4 Studio handoff | Resolve installed machine, nozzle, plate, process, filament and AMS slots. Save editable project and distinct sliced file. Reopen both, compare transforms, objects and settings, fail on substitution | Open |
| 5 Layer review | Match inspector digest and plate to review. Store top and underside plus targeted Studio layer screenshots. Exercise multi-plate, unsupported start, seam, purge and missing roof fixtures. Human reviews each finding | Open |
| 6 Learning | Import external print history, query comparable trials, expose sample counts and uncertainty. Compare nominal and printed coupons across orientations. Keep trials separate from recommendations | Manual records available, import and analysis open |
| 7 Release | Repeat on clean Mac and second user profile, run hosted CI and review redistribution rights. Publish only deliberately sanitized examples | Open |

## Acceptance sequence

1. Preserve original bytes, create a private revision and open only its copy. Record tool versions. Capture nominal body count, dimensions, topology, parameter trial and restored measurements. Reject unexpected scope changes.
2. Select the intended printable bodies explicitly. Compare independent mesh results with CAD and matched photo views. Separate cosmetic references from moving hardware. Stop at unmeasured interfaces and report missing inputs.
3. With confirmed presets only, run offline slicing and inspect the actual selected plate. Archive evidence, estimates, warnings and limitations. A changed input invalidates downstream evidence.
4. Deliver the report even if incomplete. Physical trials, dispatch and monitoring require separate decisions. Re-run the regression suite on each increment. Never put the real assembly into CI.

See [architecture](docs/architecture.md), [capabilities](docs/capabilities.md) and [dependency decisions](docs/audit.md).

## Regression priorities after field reports

Face-count changes during reversible trials and missing interface observations now have offline checks. Next add measured joint-gap response and explicit intended-overlap fixtures, then print-face persistence and first-layer orientation tests. Include a reversed part, a support entering an internal pocket and a mismatched loaded filament. Keep live printer mode and MCP scratch permissions separate from executable discovery. Network and dispatch tests remain outside offline CI.
