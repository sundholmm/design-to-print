# Roadmap

Our first milestone is a desktop organizer that meets the brief in CAD, in the slice and on the desk. The [case study](docs/organizer.md) shows the current evidence and the measurements still needed.

| Priority | What we can do today | What would demonstrate progress |
|---|---|---|
| **Now · Understand the brief** | Record required features, exclusions, interfaces and design choices. Check 60 generated and 16 hand-written planning examples | Test previously unseen briefs and measured references. Track missed requirements and unnecessary questions |
| **Now · Finish the organizer** | Recover missing divider paths, replay saved Studio jobs and compare guide coupons | Measure slot and blade, pull force and wear. Verify a complete organizer, including openings, finish, time and mass |
| **Next · Fit real objects** | Compare tolerances and suggest coupon changes from matched observations | Test a measured interface on a fresh part and report whether it reduced reprints |
| **Next · Broaden platform support** | Run offline checkout tests in CI and screen a limited subset of saved Orca exports | Meet the independent Windows and OrcaSlicer criteria below |
| **Later · More part families** | Study cases, slides, snaps, brackets, adapters and cable combs | Validate representative assemblies under defined use conditions before extending automatic correction |

## Platform work in parallel

- **P1 · [Native Windows](docs/windows.md).** Start with x64 checkout tests, SQLite and the bundled organizer. Next verify preview dependencies, workspace updates and rollback, then CAD and slicer integration. Qualify each separately.
- **P1 · [OrcaSlicer native MCP](docs/orcaslicer.md).** Target stable 2.6.0. Verify the shipped tools and replay matching tray and mixed-plate exports on macOS and Windows. Qualify export, single-object review and mixed plates independently. Bambu Studio remains the default.

[Current capabilities](docs/capabilities.md) · [Engineering backlog and acceptance tests](docs/backlog.md) · [Architecture](docs/architecture.md)
