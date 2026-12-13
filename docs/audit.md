# Repository, integration and dependency audit

For current support see the [workspace guide](workspace.md). The historical inventory below predates the Python 3.12 core minimum and version-independent preview path.

Snapshot 2026-12-12. Baseline db9a59f has seven tracked files, a single offline unittest (passed), no CI, package or distribution license. AGENTS.md carries the engineering procedure. The initial checker verifies nonempty evidence and a matching digest, accepts arbitrary 3MF bytes and tolerates reused evidence. It does not interpret images, settings or CAD. The private profile starts with incomplete P2S fields. Existing profiles must survive upgrades. Ignore rules protect new job files only, never previously tracked data.

## Source decisions

Static review of selected source, manifests, skill files where available and root licenses at these Git revisions. No reference project was installed, executed or vendored. Links point to the reviewed trees. These are engineering comparisons, not exhaustive dependency or licensing clearances.

| Source and root license | Implementation and dependencies | Decision |
|---|---|---|
| [wilsonwaters/3d-printing](https://github.com/wilsonwaters/3d-printing/tree/f5e18a1) MIT | .claude/skills/3d-print-designer/verify-model.py discovers OpenSCAD parts, checks intersecting poses, bad edges, component count and build envelope. make-bambu-3mf.py handles mesh cleanup and archive assembly with Python standard library | Adopt separate validation per body and expected dimensions. Leave authoring to SolidCraft and packaging to Studio. Avoid automatic mesh edits |
| [mfranzon/print3d](https://github.com/mfranzon/print3d/tree/911ba61) MIT | src/print3d/{pipeline,dfm,fits,doctor}.py separates job history, STL stats, declared fit classes and dependency probes. Pipeline combines plate metrics and filament totals. Python 3.11+, Pillow, mcp, external modeling and slicing tools | Use staged reports and private observations. Keep exact machine selection and distinguish embedded thumbnails from actual extrusion review. No second MCP server |
| [heyixuan2/bambu-studio-ai](https://github.com/heyixuan2/bambu-studio-ai/tree/0b83d12) MIT | scripts/bambu_studio_ai/slicing/resolve.py traverses compatibility by model, nozzle and preset. mesh/thickness.py estimates thin surface share with sampled inward rays. NumPy, trimesh, SciPy, manifold3d, Pillow, MQTT and HTTP stack | Match installed presets. Defer sampled thickness until benchmarked on thin ribs. No network generation, duplicate status client or automatic quality fallback |
| [TrillyD13/3d-printing-skill](https://github.com/TrillyD13/3d-printing-skill/tree/54e837a) MIT | scripts/preflight.py probes tools, printlog.py stores searchable JSON, project_3mf.py manipulates XML, transforms and plates. Mesh stack includes trimesh, lxml, shapely, rtree, SciPy and optional build123d | Adopt private calibration records and offline diagnostics. Avoid machine-specific defaults, archive rewrites and an additional CAD service |
| [DMontgomery40/bambu-printer-mcp](https://github.com/DMontgomery40/bambu-printer-mcp/tree/8402674) GPL-2.0 per package, GPL v2 text | 1.1.119 src/index.ts previewOfSnapshot checks SHA-256 then selects Metadata/plate_N.gcode. src/slicer/profile-flatten.ts resolves BBL inheritance. Node MCP SDK, bambu-node, MQTT, basic-ftp, JSZip, sharp and XML dependencies | Call installed MCP externally for settings, slicing, inspection and authorized status. Keep printer transport, profile flattening and preview rendering out of this project |

Recheck licenses and dependencies before any future import. Preserve applicable notices if incorporating MIT code. Review GPL obligations separately before distributing any combined implementation. The repository owner still needs to choose a project license. Vendor binaries, models, presets and credentials stay outside Git.

## Runtime inventory

Local check observed Python 3.15.2, Node 20.10.0, npx, SolidCraft 0.57.0 app via MCP and Studio 02.09.02.65 with a P2S 0.4 nozzle preset. Read-only printer status returned nozzle 0.4 and AMS material types. This proves neither a loaded plate nor material suitability. The MCP example pins the server entry package, not all transitive npm packages. Installed server identity cannot be inferred from that pin. Review npm downloads and lifecycle scripts before enabling. No Python packages are needed for runtime or tests. Use Python 3.15 with SQLite. CI tests this minor version.

SolidCraft MCP restricted access to its scratch and recovery directories. Stage an exact copy in session scratch and return exports to the private job, or configure a narrow allowed job directory locally. Check the active path before any parameter operation. Never save over a source document. The exposed Bambu guidance tool includes fit, flexures and after-slice guidance. Base design and slicing prompts depend on client support. A registered tool is not proof of successful execution.

## Optional comparison environment

The installer isolates the preview stack under local/preview315. Pinned package metadata identifies Shapely 2.2.0 as BSD 3-Clause, Pillow 13.0.0 as MIT-CMU and NumPy 2.5.5 with BSD-3-Clause, 0BSD, MIT, Zlib and CC0-1.0 terms. Wheels may bundle libraries with their own notices. No wheels or third-party source are distributed here. Review upstream notices before any redistribution. Core setup, mesh checks and demo playback need only the Python standard library.
