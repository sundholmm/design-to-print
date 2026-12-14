# Setup on macOS

Design to Print needs editable CAD, a slicer and a printer connection to do its job. Set up all of them before your first part.

## 1. Install the apps

| Install | Notes |
|---|---|
| Git and Python 3.12 or newer with SQLite | With Homebrew already installed, the installer can offer a missing Python or Node |
| [SolidCraft](https://solidcraft.io/download/) | Place it in /Applications |
| Bambu Studio | Select your actual printer, nozzle, bed and filament |
| Node 24 with npx | Starts the printer server. For example `brew install node` |
| FFmpeg 8.0 or newer | Needed by the X1, P2S, H2 and X2D cameras. For example `brew install ffmpeg` |
| Codex, Claude Code or Claude Desktop | The assistant that runs the workflow |

## 2. Install the workspace

If GitHub asks for access, sign in with an account that can clone this repository. Open Terminal and run the following.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh
```

This creates a non-Git workspace at ~/DesignToPrint from the checked-out commit and opens the setup wizard. The wizard goes through sections 3 and 4 below. Close your clients before it changes their settings and restart them afterwards. Run `./install.sh` from the workspace to reopen the wizard. See [workspace management](docs/workspace.md) for migration, updates and rollback.

Then install the packages for the geometry screen and the visual comparisons and check the result.

```sh
cd ~/DesignToPrint
./install.sh --previews
python3 -m dtp doctor
```

The doctor lists the apps, Node, FFmpeg, the preview environment, missing profile fields and the servers each client has. Fix what it reports as missing before your first part. Keep using the workspace folder for the steps below.

## 3. Set up the printer

If a Bambu server entry already works in your client, keep it and skip the credential steps.

1. Run `python3 -m dtp setup-printer` for the six profile fields. Use a short model such as P2S. Leave unknowns blank. Never put credentials in the profile.
2. For direct LAN access on a **P2S**, check **Settings → LAN Only**. Enabling it disables cloud access including Bambu Handy. On a trusted network, read the printer warnings and check **Settings → LAN Only → Developer Mode**. The wizard asks about both separately. It changes neither. Other firmware or models may differ. See the [P2S manual, section 7.3](https://csm.bblcdn.com/hub/9425242c00344b0e801b6179f9a243aa.pdf#page=69) and the [Bambu MCP setup guide](https://github.com/DMontgomery40/bambu-printer-mcp/blob/main/docs/SETUP.md#enabling-developer-mode-for-direct-lan).
3. Check Device Info for the serial and LAN or network settings for the address and access code. In Terminal run `python3 -m dtp setup-lan`. Enter the printer address, serial and LAN code at the hidden prompts. Never paste them in chat. No cloud password is needed.
4. The connection file is **plaintext**, mode 0600, in local/connection.json. Keep the workspace and backups private. To replace it, move it to private storage, repeat setup and restart your client. Existing external MCP registrations do not use this file automatically.

## 4. Connect your client

The assistant works through three MCP servers. Add all three to the client you use. If one is missing when you start a job, the assistant stops and points you back here.

| Server | What it does | How it starts |
|---|---|---|
| solidcraft | Builds, measures and exports the model | The command-line tool inside the SolidCraft app |
| bambu-printer | Slices, inspects the sliced file and reads printer status | npx and a pinned [third-party package](https://github.com/DMontgomery40/bambu-printer-mcp) |
| design-to-print | Runs the checks in this repository | `client_bridge.py` in your workspace |

The wizard previews each addition before writing and keeps existing same-name servers. A JSON config may be reformatted. To add one server outside the wizard, preview the command below, then repeat with `--apply`. Client choices are codex, claude-code and claude-desktop.

```sh
python3 -m dtp configure claude-desktop design-to-print
```

The installer targets the Codex home config.toml, project .mcp.json for Claude Code or ~/Library/Application Support/Claude/claude_desktop_config.json. Keep your daily workspace in place. After moving it, review absolute paths. To undo, remove only the entries you added and restart. For restricted clients, manually merge the preview into the appropriate configuration. See [Codex MCP](https://developers.openai.com/codex/mcp/), [Claude Code project scope](https://code.claude.com/docs/en/mcp#project-scope) and [Claude Desktop local servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

Restart the client, then check it.

| Client | First try |
|---|---|
| Codex | Open ~/DesignToPrint as a project. Ask “Run getting started and show what is installed.” |
| Claude Code | Run `claude` from ~/DesignToPrint, then `/getting-started`. Review any project MCP approval prompts. |
| Claude Desktop | Check the local tools, then ask “Read dtp_guide, run dtp_doctor and show what is installed.” |

### SolidCraft

To let a client work with the open app, enable **Let agents connect** manually in SolidCraft. Enter the port shown by your app when the wizard asks. A blank port selects headless mode. Test the live connection with `python3 -m dtp doctor --solidcraft-port PORT`, replacing PORT with that number. Look for **app connected**. If unconfirmed, check permissions, the port and whether the app is running. After client restart ask for SolidCraft version and documents. Confirm the intended copy before editing. The new server entry allows the jobs folder for exports.

### Bambu server

Review [the server](https://github.com/DMontgomery40/bambu-printer-mcp) before enabling it. On startup npx may download packages and receives the connection environment. The server exposes hardware controls. Keep tool approvals on.

After client restart ask “List the Bambu tools and read status only. Report nozzle and material types without identifiers. Do not upload, change settings or print.” If unreachable, retry once, check macOS Local Network permission and confirm the computer and printer share the intended network. Never infer dispatch readiness from connectivity.

### Design to Print

The design-to-print server offers dtp_guide, dtp_doctor, [dtp_quality and dtp_rank](docs/quality.md), [dtp_screen](docs/screen.md), [dtp_improve](docs/improve.md), dtp_compare and [dtp_experiment](docs/experiments.md). The last tool can run local Studio slices when explicitly requested. It does not expose a shell or print commands. Only approve sharing outputs you intend the client to see.

For a visual comparison follow [Compare details](docs/previews.md). Try asking “Compare 0.42 and 0.32 mm lines on my part at a height through the thin detail. Show the PNG.”

## 5. Start your own project

The system ships no sample parts, so the first job is your own.

> Start a fresh revision for this part. Use the attached photos, ask for missing fit measurements, and show a measured model and a full-scale test coupon. Prepare a slice only with confirmed settings. Stop before printing.

Keep personal jobs and calibration history in jobs/ and local/. See the [review procedure](AGENTS.md). Explicit approval is required for every physical print.
