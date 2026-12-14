---
name: getting-started
description: Check a fresh design-to-print checkout and start the user's first job in Codex or Claude Code.
---

From the project root read QUICKSTART.md. Run ./install.sh --offline, then python3 -m dtp doctor. Report what is installed and what is missing. SolidCraft, Bambu Studio, Node, the preview environment and the solidcraft, bambu-printer and design-to-print servers are all needed. For each missing item give the matching step from QUICKSTART.md, and start no job until the servers are in place. The system ships no sample parts. A first run starts from the user's own part.

Ask what the user wants to make. Run python3 workflow.py init NAME for a fresh job and follow AGENTS.md from the brief onward. Do not change the user's open design. Stop before slicing unless asked.

For an interactive setup, direct the user to run ./install.sh in their own terminal. Never collect printer credentials through chat. Use the local doctor for installation state. Only check live status if authorized. Setup grants no permission to slice, upload, change printer settings or print.
