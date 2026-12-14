# Roadmap

The system is generic. It carries no templates or correction loops for a particular kind of part. Every check works from the brief, the exported mesh, the recorded loads and the actual slice.

Our first milestone is one functional part with a real mating interface that passes its physical trial, where the checks flagged the risks before the print. The second is an unrelated part reaching the same point without part-specific code.

| Priority | What we can do today | What would demonstrate progress |
|---|---|---|
| **Now · Predict before printing** | Record loads, compare print orientations, screen the mesh and compare the sliced pose with the chosen one | A flexing or loaded feature whose physical trial matches what the review predicted |
| **Now · Learn from each print** | Store observations and failures in a private history by design lineage | Results keyed by material, process and feature type that inform an unrelated part |
| **Next · Fit real objects** | Compare tolerances and suggest coupon changes from matched observations | Test a measured interface on a fresh part and report whether it reduced reprints |
| **Next · Broaden platform support** | Run offline checkout tests in CI and screen a limited subset of saved Orca exports | Meet the independent Windows and OrcaSlicer criteria below |

## Platform work in parallel

- **P1 · [Native Windows](docs/windows.md).** Start with x64 checkout tests, SQLite and the bundled demo. Next verify preview dependencies, workspace updates and rollback, then CAD and slicer integration. Qualify each separately.
- **P1 · [OrcaSlicer native MCP](docs/orcaslicer.md).** Target stable 2.6.0. Verify the shipped tools and replay matching single-object and mixed-plate exports on macOS and Windows. Qualify export, single-object review and mixed plates independently. Bambu Studio remains the default.

[Current capabilities](docs/capabilities.md) · [Engineering backlog and acceptance tests](docs/backlog.md) · [Architecture](docs/architecture.md)
