# Compare corrections on separate copies

Ask the assistant to **check the part for thin or awkward features, compare better orientations and show what changed**. The [geometry screen](screen.md) returns specific proposals and the measurements behind them. Automatic changes are limited to rigid rotations for single-shell STL files and named features in trusted CAD examples. The assistant must confirm protected faces and fit requirements before applying ideas to a real design.

## Try an orientation change

Install the [preview environment](../QUICKSTART.md#3-try-editable-cad-or-visual-comparisons) in the workspace. Use a fresh study name and replace `my-part` with the source job containing a binary STL in mm.

```sh
local/preview-env/bin/python -m dtp.improve placement-study --source my-part --file model.stl --layer 0.2
```

The client tool is `dtp_improve` with `mode="orientation"`, `name`, `source` and optional `file`, `layer` and `minimum`. The latter is a design thickness in mm. A measured shortfall blocks selection because rotation cannot add material. Recheck the affected wall in CAD. Unknown distances remain unknown.

1. Copy the mesh into a new private job. Compare the six axis directions. Keep the existing pose when it already shares the best screen result. If no stable planar pose is found, stop.
2. Make a separate export for each shortlisted alternative. Apply its proper rotation and bed translation. Check the inverse transform against every original vertex within 0.0001 mm. Verify extents, signed volume, shell and bed contact after export.
3. When the source job has a functional [force and orientation record](mechanics.md), the study reports tensile alignment for every candidate. It adds 45° tilts about X and Y as analysis rows. These need supports and are not exported. A favoured pose that puts critical tension across layers ends the study with status `conflict` and no preferred pose. Compare the tilted rows, a side pose or a split. Without a record the study stays geometry-only.
4. Compare consecutive horizontal sections through the transformed triangles. Prefer a stable pose with less peak exposure, then fewer exposed sections, less downward projection and larger contact. Review finish, fit, load direction, build limits and actual support behavior before accepting the change.

The interval defaults to **0.2 mm as a geometric experiment**. The tool samples the middle of each interval and reports where the section extends beyond the previous one, with a 0.02 mm contour allowance and a 0.000001 mm² area cutoff. A partial final interval is included. This can miss small features and cannot tell a printable bridge from an unsupported span. Zero exposed sections makes a candidate worth checking in the slicer. It cannot certify support-free printing. Reports stop at 2,000 sections or 50 million triangle visits per layout.

## Try reinforcement in editable CAD

```sh
local/preview-env/bin/python -m dtp.improve root-study --bracket
local/preview-env/bin/python -m dtp.improve more-access --bracket --access-radius 7
```

The equivalent tool mode is `bracket` with a fresh `name`. It uses the installed SolidCraft CLI and only the digest-checked [fictional exercise](../examples/bracket/brief.md). No job-provided script or open document is executed or modified.

The baseline export must show a re-entrant edge at the known root. Compare a fillet with a straight triangular brace across the width. Choose the smallest 0.1 mm size for each treatment that meets the nominal gain. Stay within 1–6 mm and reserve another 0.25 mm for access. All examples use +Z up. The following limits illustrate trade-offs, without prescribing dimensions for another part.

| Option | Default | Protected outcome |
|---|---:|---|
| `--min-gain` | 3 mm² | Extra material in the root cross section, measured at X = 23.135 mm |
| `--access-radius` | 5.5 mm | Clear radius above each bore against the inside root |
| `--max-added` | 400 mm³ | Maximum additional CAD solid volume, independent of infill or filament mass |

Compare CAD stage volumes with analytic expectations. Check the exported envelope and inspect each bore at three depths. Compare the root profile with the specified fillet or brace, perturb the named parameter by −0.2 mm on a copy, restore it and repeat the measurements. Reject failed constraints before minimizing the largest flagged internal turn and then the additional volume. Edges under 45° are outside the sharp-edge detector. A zero score means no flagged edges. Section area and corner angle cannot establish an allowable load or predict actual strength.

## Read the result

Open `jobs/NAME/report.md` and `result.json` for the decision, rejected options and candidate jobs. A comparison PNG accompanies a successful change. Each candidate keeps its own mesh, section data, screen, and review record. CAD candidates include native files, STEP, views and trial measurements. Review with `python3 workflow.py check NAME-VARIANT`. Changed files invalidate the associated evidence. Conflicts, tool failures or missing checks leave the study incomplete. Always resolve unmeasured interfaces with a full-scale trial before releasing a real part. No command here slices or starts a print.
