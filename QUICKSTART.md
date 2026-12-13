# First run on macOS

## 1. Try it without hardware

Use Git and Python 3.12 or newer with SQLite. If GitHub asks for access, sign in with an account that can clone this repository. Open Terminal and run the following.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh --workspace "$HOME/DesignToPrint" --offline
cd ~/DesignToPrint
python3 -m dtp demo organizer
```

This creates a non-Git workspace from the checked-out commit. Keep using that folder for the steps below. To run the setup wizard immediately instead, use `./install.sh` from the checkout. See [workspace management](docs/workspace.md) for migration, updates and rollback.

Look for **mesh_pass true** and **print_ready false**. Open the reported Markdown file. The first run uses jobs/demo-organizer-001/. Each repeat gets a new directory. No CAD app, account with a printer vendor, credentials or network connection is needed after cloning. Missing optional apps and printer settings are normal. A workflow review should still say incomplete.

## 2. Choose a client

Run `./install.sh` in your own Terminal for interactive setup. Press Return to skip any optional step. With Homebrew already installed it can offer missing Python or Node. Install the desktop apps yourself. The wizard previews additions before writing and keeps existing same-name servers. A JSON config may be reformatted. Close clients before changing their settings and restart afterwards.

| Client | First try |
|---|---|
| Codex | Open ~/DesignToPrint as a project. Ask “Run the getting-started demo and show the result.” The repository skill uses the shell. |
| Claude Code | Run `claude` from ~/DesignToPrint, then `/getting-started`. Review any project MCP approval prompts. |
| Claude Desktop | In the wizard choose claude-desktop and add **design-to-print**. Quit and reopen Claude, check the local tools, then ask “Read dtp_guide, run dtp_demo for organizer and show the image and measurements.” |

The design-to-print server is optional for clients with shell access. It offers dtp_guide, dtp_doctor, dtp_demo, [dtp_quality and dtp_rank](docs/quality.md), [dtp_redesign](docs/redesign.md), [dtp_screen](docs/screen.md), [dtp_improve](docs/improve.md), dtp_compare and [dtp_experiment](docs/experiments.md). The last tool can run local Studio slices when explicitly requested. It does not expose a shell or print commands. Only approve sharing outputs you intend the client to see.

For a single addition, preview the command below, then repeat with `--apply`. Client choices are codex, claude-code and claude-desktop. Server choices are design-to-print, solidcraft and bambu-printer.

```sh
python3 -m dtp configure claude-desktop design-to-print
```

The installer targets the Codex home config.toml, project .mcp.json for Claude Code or ~/Library/Application Support/Claude/claude_desktop_config.json. Keep your daily workspace in place. After moving it, review absolute paths. To undo, remove only the entries you added and restart. For restricted clients, manually merge the preview into the appropriate configuration. See [Codex MCP](https://developers.openai.com/codex/mcp/), [Claude Code project scope](https://code.claude.com/docs/en/mcp#project-scope) and [Claude Desktop local servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## 3. Try editable CAD or visual comparisons

Install SolidCraft in /Applications. Run `python3 -m dtp demo coupon --rebuild` for native .sc files, STEP, new meshes and measurements. This runs the SolidCraft CLI independently from your open tabs.

To let a client work with the open app, enable **Let agents connect** manually in SolidCraft. Choose the solidcraft server in setup and enter the port shown by your app. A blank port selects headless mode. Test the live connection with `python3 -m dtp doctor --solidcraft-port PORT`, replacing PORT with that number. Look for **app connected**. If unconfirmed, check permissions, the port and whether the app is running. After client restart ask for SolidCraft version and documents. Confirm the intended copy before editing. The new server entry allows the jobs folder for exports.

For visual comparisons run `./install.sh --previews` and follow [Compare details](docs/previews.md). Try asking “Run the detail demo. Compare 0.42 and 0.32 mm lines at Z 1.01, then add a +0.10 mm outline offset with the 0.42 mm line. Show the PNG.”

## 4. Optional printer connection

Skip this section for demos. If an existing server works, keep it and skip credential setup.

1. Install Bambu Studio and select your actual printer, nozzle, bed and filament. Run `python3 -m dtp setup-printer` for the six profile fields. Use a short model such as P2S. Leave unknowns blank. Never put credentials in the profile.
2. For direct LAN access on a **P2S**, check **Settings → LAN Only**. Enabling it disables cloud access including Bambu Handy. On a trusted network, read the printer warnings and check **Settings → LAN Only → Developer Mode**. The wizard asks about both separately. It changes neither. Other firmware or models may differ. See the [P2S manual, section 7.3](https://csm.bblcdn.com/hub/9425242c00344b0e801b6179f9a243aa.pdf#page=69) and the [Bambu MCP setup guide](https://github.com/DMontgomery40/bambu-printer-mcp/blob/main/docs/SETUP.md#enabling-developer-mode-for-direct-lan).
3. Check Device Info for the serial and LAN or network settings for the address and access code. In Terminal run `python3 -m dtp setup-lan`. Enter the printer address, serial and LAN code at the hidden prompts. Never paste them in chat. No cloud password is needed.
4. The optional connection file is **plaintext**, mode 0600, in local/connection.json. Keep the workspace and backups private. To replace it, move it to private storage, repeat setup and restart your client. Existing external MCP registrations do not use this file automatically.
5. The wizard's bambu-printer entry uses npx and a pinned third-party package. Upstream recommends Node 24. The X1, P2S, H2 and X2D cameras also need FFmpeg 8.0 or newer on your PATH, for example `brew install ffmpeg`. `python3 -m dtp doctor` reports both. Review [the server](https://github.com/DMontgomery40/bambu-printer-mcp) before enabling it. On startup npx may download packages and receives the connection environment. The server exposes hardware controls. Keep tool approvals on.
6. Restart the client. Ask “List the Bambu tools and read status only. Report nozzle and material types without identifiers. Do not upload, change settings or print.” If unreachable, retry once, check macOS Local Network permission and confirm the computer and printer share the intended network. Never infer dispatch readiness from connectivity.

## 5. Start your own project

> Start a fresh revision for this part. Use the attached photos, ask for missing fit measurements, and show a measured model and a full-scale test coupon. Prepare a slice only with confirmed settings. Stop before printing.

Keep personal jobs and calibration history in jobs/ and local/. See the [review procedure](AGENTS.md). Explicit approval is required for every physical print.
