# Roadmap

The system is generic. It carries no templates or correction loops for a particular kind of part. Every check works from the brief, the exported mesh, the recorded loads and the actual slice.

The first milestone is one functional part with a real mating interface that passes its physical trial, where the checks flagged the risks before the print. The second is an unrelated part reaching the same point without part-specific code.

| Priority | Works today | Next proof |
|---|---|---|
| **Now · Predict before printing** | Record loads, compare print orientations, screen the mesh and compare the sliced pose with the chosen one | A flexing or loaded feature whose physical trial matches what the review predicted |
| **Now · Learn from each print** | Save results from chat, good and bad, in a private history by feature type, material and conditions | A result from one part that informs an unrelated part |
| **Next · Fit real objects** | Compare tolerances and suggest coupon changes from matched observations | A measured interface on a fresh part with fewer reprints |
| **Next · More platforms** | Offline tests in CI on Linux and Windows. A reader for a narrow set of saved Orca exports | [Windows](docs/windows.md) beyond the offline core. [OrcaSlicer](docs/orcaslicer.md) with real exports, starting at stable 2.6.0 |
