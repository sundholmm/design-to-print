# Native Windows support plan

**Status: planned.** The offline Python tools are the first target. The supported [daily setup](../QUICKSTART.md) assumes macOS, and [offline CI](../.github/workflows/offline.yml) runs on Ubuntu. Neither establishes Windows compatibility.

Start with Windows 11 x64, native Python and PowerShell. Run the client, CAD and slicer in the same Windows session so they share file paths. [SolidCraft](https://solidcraft.io/download/) publishes Windows desktop and CLI packages, and [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer/releases) publishes Windows builds. Test the actual MCP capabilities separately. Windows support for the offline tools can proceed before OrcaSlicer 2.6.0.

## First Windows test

Use a clean development checkout with Python 3.15 and SQLite. From the repository root in PowerShell, try the following developer smoke test. Use the same interpreter for every command. This test has yet to run on Windows.

```powershell
python -c "import sqlite3, sys; print(sys.version, sqlite3.sqlite_version)"
python -m dtp setup
python -m dtp demo organizer
python -m dtp.benchmark
```

Expect a fresh report under `jobs/`, `mesh_pass` true and `print_ready` false. Expect 60 passing cases with 20 each of `planned`, `infeasible` and `needs_input`. Zero builds and slices are expected. Repeat in a path containing spaces and non-ASCII characters. Use only bundled data. This exercises the checkout, without installing a daily workspace, configuring a client or contacting hardware.

## Port in stages

| Stage | Current dependency | Work and acceptance test |
|---|---|---|
| 1. Offline core | [CI](../.github/workflows/offline.yml) invokes a shell installer. Some tests create symlinks or assume Unix permission bits. | Add a Windows runner alongside Ubuntu. Start with the smoke test, mesh, quality and fit tests. Cover SQLite history, UTF-8 reports, file locks and saved evidence replay. Track unsupported tests explicitly. |
| 2. Tools and previews | [Installer](../install.sh) uses shell and Homebrew. [Client bridge](../client_bridge.py) looks for `bin/python`. [Diagnostics](../dtp/local.py) reads Mac app bundles. | Share Python setup logic across shell and PowerShell. Resolve executables and resources centrally from explicit local settings, platform defaults and PATH. Test `Scripts/python.exe`, optional binary wheels and a missing dependency. Verify a generated preview and report. |
| 3. Daily workspace | [Workspace manager](../workspace.py) uses `fcntl.flock`, `O_NOFOLLOW`, executable bits and linked entry points. [Path resolution](../dtp/paths.py) separates managed software from private data. | Implement Windows locking and managed entry points that work for a standard user without symlink privileges. Preserve manifest checks and reject unexpected redirects, including junctions. Test installation, interrupted updates, rollback, concurrent installers and edited managed files. Keep `jobs/` and `local/` intact and the daily workspace outside Git. |
| 4. CAD and client setup | [CAD rebuilds](../dtp/demo.py) use a fixed Mac CLI path. [Onboarding](../dtp/onboard.py) assumes Mac paths for SolidCraft and Claude Desktop. | Locate the separate Windows CLI, verify its version and test a standalone coupon rebuild, STEP and mesh checks. Confirm the [live MCP session](https://docs.solidcraft.io/guide/mcp.html) separately. Preview client configuration changes and preserve existing entries. |
| 5. Slicing and review | [Studio launcher](../dtp/studio.py) and [preset catalogue](../dtp/profiles.py) use app bundle paths. The current reader expects Studio output. | First replay a shared, immutable slice on both systems and compare plate, digest, measured paths and findings. Run the [native Orca MCP pilot](orcaslicer.md) using the same mesh inputs on Windows. Qualify Windows Studio discovery and export independently. Preserve the macOS launch guard. |
| 6. Optional printer connection | The [Bambu launcher](../client_bridge.py) checks Unix ownership and permissions and executes `npx` directly. | Keep LAN setup out of the initial port. Design Windows private storage and access checks, then test Node process launch and redaction with dummy settings. Validate file-only inspection separately from any live printer connection. |

Report support by stage, OS, CPU architecture and tested versions. A working demo qualifies only the offline path. Release the daily installer after update and privacy checks pass on a clean Windows account. Keep CAD, slicing and printer capabilities individually optional.
