# Daily work and software updates

The Git checkout holds reusable code and examples. Open **~/DesignToPrint** in Codex or Claude Code for daily work. The installer creates this private directory outside Git and links the assistants, commands and documentation to the active software under system/. It uses Python 3.15 with SQLite on macOS. No Git repository is created there.

## From the development checkout

| Command | Effect |
|---|---|
| `./install.sh` | Install the checked-out commit and offer interactive setup. Repeat to reopen setup without replacing software. |
| `./install.sh --workspace "$HOME/DesignToPrint" --offline` | Install without the wizard or a network fetch. Choose another empty directory outside Git if desired. Repeat the same workspace option for subsequent operations. |
| `./install.sh --update` | Fetch origin/main, test a staged copy and install the published software without changing your checkout or branch. Use only a trusted origin. |
| `./install.sh --update --from-local` | Test the current tracked working files, including uncommitted edits. Stage new software files first. Untracked files are excluded. |
| `./install.sh --rollback` | Restore the newest saved software version. The version replaced becomes the next rollback target. |
| `./install.sh --offline` | Legacy in-place setup for checkout testing. No separate installation. |

Close running clients during updates. Restart clients afterwards. The source checkout supplies the updater itself. Keep it current using normal Git practices. The installed setup wizard can be rerun from the workspace with `./install.sh`. Install optional visuals there with `./install.sh --previews`. Re-run this command if preview requirements change. The interpreter, packages and external apps are outside software rollback.

## Private files

- Store designs, photos and evidence in jobs/. Store machine settings, observations and calibration history in local/. Neither directory participates in software updates.
- For an existing installation, close active jobs and copy your selected job directories into jobs/ and existing profile into local/profile.json. Preserve a private backup first. Copy a calibration database only while closed. Leave caches, virtual environments and .git in the checkout. Never paste access codes into chat. Recreate LAN settings through setup if needed.
- Client entries can point to an older checkout. Review existing paths manually before switching. The wizard leaves same-name servers alone. Keep unrelated client settings. Set the SolidCraft export folder to your daily jobs directory if configured separately.
- Never edit managed files through root links. Save personal notes separately. If a managed file is changed, added or removed, the next update or rollback stops and reports the affected paths. Copy edits elsewhere and reconcile the managed files before retrying.
- Each changed installation saves its previous software under backups/. Identical updates do nothing. Backups exclude personal data. **Back up jobs/ and local/ separately** to a private destination. If an interruption leaves system/ absent during a swap, inspect the newest backup before restoring that directory as system/.

## Development checks

Run `python3 -m unittest -v` at the checkout root to discover the core suite in `tests/`. To run one module, use its package name, for example `python3 -m unittest -v tests.test_mesh`. After `./install.sh --previews`, run `local/preview315/bin/python -m unittest -v` there to include the optional comparisons. `./install.sh --engineering` adds the [independent mesh checks](screen.md#independent-mesh-checks) and their tests. Workspace tests use a temporary Git origin, exercise updates and rollback and verify private files survive.
