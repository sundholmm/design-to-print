# OrcaSlicer

Bambu Studio is the supported slicer. For OrcaSlicer there is an experimental reader for saved exports. It is tested on synthetic archives only. No real Orca export and no native Orca MCP session has been verified.

## Screen a saved export

Use a fresh private job with the binary model.stl, NAME.3mf and NAME.gcode.3mf. Set revision, plate 1, sliced_file and sha256 in review.json. Run `python3 -m dtp.orca NAME` or call `dtp_orca_replay` with the name. Both are read-only and return a pending JSON report.

The reader accepts a translated, single-object, single-plate export with the Bambu-style archive layout, absolute linear XY, relative extrusion and role, width, object and layer annotations. Anything else stops the check. It compares the mesh, settings, slice digest and any supplied inspection receipt, and records producer, version, archive member, digests and per-layer path counts.

A successful run still leaves Orca preset validation, path coverage and previews unverified. The [upstream writer](https://github.com/OrcaSlicer/OrcaSlicer/blob/main/src/libslic3r/GCode.cpp) varies annotations by printer, so an export from another printer may be rejected.

Run `python3 -m unittest tests.test_orca` for the rejection tests.

## Native MCP

OrcaSlicer is adding its own MCP server, expected in stable 2.6.0. See the [upstream merge](https://github.com/OrcaSlicer/OrcaSlicer/pull/17819) and the [MCP guide](https://github.com/OrcaSlicer/orcaslicer-mcp-skills/blob/main/skills/orcaslicer-mcp-skills/SKILL.md). Nothing here uses it yet.
