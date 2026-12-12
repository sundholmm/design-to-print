---
name: getting-started
description: Run the design-to-print getting-started demo, help a new user choose an example, or diagnose a fresh checkout in Codex or Claude Code.
---

From the project root read QUICKSTART.md. Run ./install.sh --offline and python3 -m dtp demo organizer for a first try. Use coupon or bracket instead when requested. A demo creates its own fresh job. Do not initialize a second job or change the user's open design.

Use the returned job name to open report.md, mesh.json and brief.md. Show the reference image and actual measured mesh extents. Explain what passed and what remains pending. With an explicit request for editable example CAD, use the same demo with --rebuild, inspect the saved stages and check the new export. A failure is a finding. Do not substitute bundled evidence for a failed rebuild.

For an interactive setup, direct the user to run ./install.sh in their own terminal. Never collect printer credentials through chat. Use the local doctor for installation state. Only check live status if authorized. End a demo without slicing, uploading, changing printer settings or printing. For later physical design tasks follow AGENTS.md.
