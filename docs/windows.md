# Windows

Only the offline core runs on Windows. [CI](../.github/workflows/offline.yml) tests it on Windows x64 with Python 3.12 and 3.15, from a path with spaces and accented characters. The installer, daily workspace, CAD, slicing and printer connection are macOS only.

## Smoke test

Use a development checkout with Python 3.12 or newer and SQLite. Run this in PowerShell from the repository root.

```powershell
$env:PYTHONUTF8 = '1'
python -c "import sqlite3, sys; print(sys.version, sqlite3.sqlite_version)"
python -m dtp setup
python workflow.py init smoke
python -m unittest -v tests.test_mesh tests.test_quality tests.test_fit tests.test_local tests.test_orca
```

Expect a fresh job under `jobs/` with a pending review.

## What is still macOS only

| Area | Where | What blocks Windows |
|---|---|---|
| Installer | [install.sh](../install.sh) | Shell and Homebrew |
| Diagnostics | [dtp/local.py](../dtp/local.py) | Reads Mac app bundles |
| Daily workspace | [workspace.py](../workspace.py) | `fcntl.flock`, `O_NOFOLLOW`, executable bits and symlinked entry points |
| Client setup | [dtp/onboard.py](../dtp/onboard.py) | Mac paths for SolidCraft and Claude Desktop |
| Slicing | [dtp/studio.py](../dtp/studio.py), [dtp/profiles.py](../dtp/profiles.py) | App bundle paths |
| Printer connection | [client_bridge.py](../client_bridge.py) | Unix ownership and permission checks |

The CAD CLI path is already configurable in [dtp/integrations.py](../dtp/integrations.py), and the client bridge resolves `Scripts/python.exe`. Some tests create symlinks or assume Unix permission bits and are excluded from the Windows job.
