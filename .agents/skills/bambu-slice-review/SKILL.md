---
name: bambu-slice-review
description: Check a Bambu Studio project, sliced plate or manufacturing report against this checkout's private profile and actual toolpath evidence before delivery.
---

Follow AGENTS.md and docs/engineering-v1.md. Run python3 -m dtp doctor. Compare live authorized status and get_slice_settings with the exact installed presets. Confirm the physical build surface and filament choice. Stop slicing on any mismatch.

Read available FDM prompts and design_guidance as applicable. Preserve editable Studio project and distinct sliced archive. Keep one selected plate per job. Use inspect_print_file with zero-based plate_index and include_preview when available. Compare the returned digest with workflow.py hash. Save actual previews privately. Review targeted layers in Studio Preview, including first extrusion and roofs. Record missing views as pending. Read fdm_after_slice after slicing.

For functional parts follow docs/mechanics.md. Confirm each object's rotation on the plate against its selected pose, including rotated exports, duplicates and shared plates. Save first-layer and root path previews per object and inspect continuity at roots, seams, walls, supports and tiny starts. Bind material, process and the slice digest. Check that seams and support contacts stay off faces that must look good, slide or seat flat. A clean slice in a convenient pose never offsets tension across layers at a critical root. Keep unknown transforms pending.

Record estimates, warnings, AMS mapping and unresolved trials. Run workflow.py check and show evidence and gaps. Stop at delivery. This skill never grants permission to upload, start, interrupt or monitor a print.
