# Roadmap

The product is a reviewable job for one revision and one plate. An incomplete report is a useful outcome. No milestone grants dispatch permission.

| Milestone | Work and exit test | State |
|---|---|---|
| 0 Inventory | Read baseline, run original suite, inspect reference sources and licenses, probe connected tools without writes to hardware | [Audit](docs/audit.md) |
| 1 Local foundation | Idempotent setup, redacted doctor, local skills and CI. A blank checkout runs offline, preserves edits on repeat and reports missing hardware | First increment |
| 2 Independent checks | Compare binary STL bounds and volume against named CAD body, check winding and components. Reject corrupt and stale slice evidence. Run real copy plus negative fixtures | First increment, limited coverage |
| 3 Geometry and fit | Record datums, tolerances and provenance per feature. Compare cylinder axes to physical measurements. Add STEP round trip, section checks, intersection tests and mechanism sweep. Fail on known collisions and detached features | Open |
| 4 Studio handoff | Resolve installed machine, nozzle, plate, process, filament and AMS slots. Save editable project and distinct sliced file. Reopen both, compare transforms, objects and settings, fail on substitution | Open |
| 5 Layer review | Match inspector digest and plate to review. Store top and underside plus targeted Studio layer screenshots. Exercise multi-plate, unsupported start, seam, purge and missing roof fixtures. Human reviews each finding | Open |
| 6 Learning | Query matched calibration observations, expose sample counts and uncertainty. Compare nominal and printed coupons across orientations. Keep trials separate from recommendations | Storage first, analysis open |
| 7 Release | Repeat on clean Mac and second user profile, run hosted CI and review redistribution rights. Publish only deliberately sanitized examples | Open |

## Acceptance sequence

1. Preserve original bytes, create a private revision and open only its copy. Record tool versions. Capture nominal body count, dimensions, topology, parameter trial and restored measurements. Reject unexpected scope changes.
2. Select the intended printable bodies explicitly. Compare independent mesh results with CAD and matched photo views. Separate cosmetic references from moving hardware. Stop at unmeasured interfaces and report missing inputs.
3. With confirmed presets only, run offline slicing and inspect the actual selected plate. Archive evidence, estimates, warnings and limitations. A changed input invalidates downstream evidence.
4. Deliver the report even if incomplete. Physical trials, dispatch and monitoring require separate decisions. Re-run the regression suite on each increment. Never put the real assembly into CI.

See [architecture](docs/architecture.md), [capabilities](docs/capabilities.md) and [dependency decisions](docs/audit.md).

## Regression priorities after field reports

Face-count changes during reversible trials and missing interface observations now have offline checks. Next add measured joint-gap response and explicit intended-overlap fixtures, then print-face persistence and first-layer orientation tests. Include a reversed part, a support entering an internal pocket and a mismatched loaded filament. Keep live printer mode and MCP scratch permissions separate from executable discovery. Network and dispatch tests remain outside offline CI.
