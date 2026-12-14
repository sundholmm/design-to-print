# Capability matrix

| Stage | Owner | Evidence and coverage |
|---|---|---|
| [Brief and strategy](studies.md) | dtp_design | Structured facts and feature constraints, limited English parsing, private photo references, tray and cup alternatives. Assistant verifies intent |
| [Print quality](quality.md) | dtp_quality and dtp_rank | Offline design suggestions, defect trials and comparison of reviewer inputs. Selected layer region checks and matched process comparisons. Physical validation pending |
| [Missing divider](repair.md) | dtp_repair | Bounded CAD rebuild and re-slice of a symmetric tray, checked across pocket layers. Reproduced with real Studio paths. Physical checks pending |
| [Removable guide](slot.md) | python -m dtp.slot | Full-scale blade and guide, automatic clearance trials with matched Studio slices, and a checked shared plate for several guides. Demonstration joint only |
| [Automatic revision](redesign.md) | dtp_redesign and SolidCraft CLI | Measured correction and restart for symmetric trays. Round and square cups support build and parameter trial. Measured CAD cuts, STL sections, reversible trial, infeasible stop and revision evidence checks. No generic CAD repair |
| [Correction studies](improve.md) | dtp_improve | Rigid reorientation and adjacent section checks for single-shell meshes. Fillet and brace trials for the fixed bracket example only. No generic reinforcement or strength certification |
| [Force and orientation](mechanics.md) | dtp_mechanics, dtp_review and workflow.py | Load and pose record, tensile alignment flags, snap travel, per-object pose check on Studio archives, matched trial bookkeeping and failure history. Synthetic fixtures only. No strength calculation |
| Photo or sketch intake | Codex + brief | Manual provenance. No automatic scale recovery |
| Parametric modeling | SolidCraft | Live copy opened, measured, varied and restored. Native copy and STEP exported or retained |
| Feature geometry | SolidCraft measure, body_topology | Closed bodies and cylinder data observed. Manufacturing tolerances and fit unproven |
| Reference comparison | SolidCraft screenshot, compare_picture | CAD views captured. Physical reference comparison pending |
| Mesh | Offline verifier | Binary STL checks only. Exact bounded triangle contacts in screen and optional mesh scan. Global minimum wall and STEP equivalence pending |
| [Geometry screen](screen.md) | dtp_screen | Sampled thickness, inside corners, section dips and overhang maps for six directions plus an optional custom pose. No strength or support prediction |
| Fit and FDM | design_guidance + reviewer | Fit and flexure guidance reachable. Coupon, loads and motion review pending |
| Machine | Studio + get_printer_status | Installed preset and live nozzle observed. Installed system catalog and offline six-field comparisons. Physical plate and mapping require confirmation |
| Projects | Studio, get_slice_settings, slice_stl | Eight single-plate detail projects sliced via local Studio CLI. GUI round trip pending |
| [Experiments](experiments.md) | dtp.experiment and dtp_experiment | Classic and Arachne gauge compared across 80 layers. Only translated single-part gauges with linear paths and constant feature ordering |
| Toolpaths | inspect_print_file + Studio Preview | Digest-bound top and underside supported by MCP. Layer inspection requires separate evidence |
| Review | workflow.py | Local checks cannot establish physical readiness |
| Monitoring | Bambu MCP on request | Status tested. No physical trial or camera assessment |
| Calibration | Private SQLite | Matched measurements suggest a coupon change. No automatic adjustment |
| Detail comparison | Optional dtp.preview and dtp_compare | Common-scale offset and line-width PNG from binary STL. Geometric estimate only |
| [Orca export screening](orcaslicer.md) | dtp_orca_replay | Synthetic single-object archives only. Native MCP and real exports pending |
| Client setup | macOS installer | Codex, Claude Code and Claude Desktop config generation. Check each live client after restart |
| Example playback | Local demo command or dtp_demo | Offline jobs with real meshes and references. Native rebuild requires SolidCraft CLI |
