# Design to print

Turn a sketch, photo or description into an editable SolidCraft design, check the exported geometry and review the slice with **Codex, Claude Code or Claude Desktop**. Try the examples without a printer. The setup and demo commands never start a print.

[Quickstart](QUICKSTART.md) · [Visual comparisons](docs/previews.md) · [Capability matrix](docs/capabilities.md) · [Roadmap](ROADMAP.md)

## Start with the object

Describe what you want to make and how you will use it. The assistant should choose a design approach, explain the most important trade-off and check the surfaces you will see and touch. Try the offline [quality planner](docs/quality.md) with `python3 -m dtp quality "A three-pocket desk organizer with a label"`. Its suggestions still need a design and slice review.

Try the [automatic organizer revision](docs/redesign.md) on macOS with SolidCraft and the preview environment. The exercise measures an undersized pocket, moves two dividers and verifies the new export. It also demonstrates when a design must stop.

## Create your personal workspace

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh
cd ~/DesignToPrint
python3 -m dtp demo organizer
```

Use Git and Python 3.15. Skip the optional setup prompts to try a demo without hardware. Open **~/DesignToPrint** for daily work. The separate Git checkout is for development and updates. No printer data or jobs are imported automatically. For Claude Desktop add the **design-to-print** server. Then ask your assistant to **run the getting-started demo and show the results**.

From the development checkout, `./install.sh --update` fetches the published main branch. Use `--update --from-local` for tracked development changes or `--rollback` to restore the previous software. See [workspace management](docs/workspace.md) for private data, backups and offline use.

## What a run produces

These are actual SolidCraft renders from the included parametric scripts. The example reports use the corresponding exported STL files. Rebuild any example with `python3 -m dtp demo NAME --rebuild` when SolidCraft is installed. Each run creates a separate private job.

| [Desk organizer](examples/organizer/brief.md) | [Pin and bore coupon](examples/coupon/brief.md) | [Replacement bracket](examples/bracket/brief.md) |
|---|---|---|
| ![Organizer with three blind pockets](examples/organizer/model.png) | ![Full-scale gauge plate with three bores](examples/coupon/model.png) | ![Angle bracket with a mounting flange](examples/bracket/model.png) |
| `organizer` · [Mesh report](examples/organizer/example-report.md) | `coupon` · [Mesh report](examples/coupon/example-report.md) | `bracket` · [Mesh report](examples/bracket/example-report.md) |
| 72 × 30 × 48 mm, one connected shell | Separate 6 mm pin and three bore sizes | 48 × 24 × 24 mm, mounting dimensions pending |

The organizer mesh measured 77,150.46 mm³ against a calculated 77,139.83 mm³. That difference is about 0.014%, within the demo’s 0.1% volume tolerance. The report still leaves physical fit and slicing open.

## See what changes before printing

The `detail` demo has nine fins from 0.20 to 0.60 mm wide. The comparison below comes from an actual XY section of its exported mesh. Red marks material a circular line footprint cannot cover while staying inside the outline.

![Three geometric comparisons of thin fins at two line widths and a positive outline offset](examples/detail/comparison.png)

The 0.42 mm footprint flags five fins. At 0.32 mm it flags three. Growing the outline also changes clearances. These are geometric estimates. Inspect actual G-code before deciding what will print. [Reproduce this image](docs/previews.md) or inspect the [measurements](examples/detail/comparison.json).

### What survived slicing?

![Middle layer from eight Studio slices of the nine-fin gauge, with G-code paths over the STL](examples/detail/toolpaths.png)

With a P2S profile, a 0.4 mm nozzle and 0.20 mm layers, Classic retained four or six fins as predicted. Arachne retained all nine at three probe positions across all ten layers. At 65% minimum bead width, Studio annotated a 0.303 mm path for the 0.200 mm fin. That extra width could narrow gaps in lettering. These are slicer results. No physical widths were measured.

[Run the experiment or compare saved slices](docs/experiments.md). The report keeps warnings visible, including the T65535 processor error observed in these slices. It never grants print approval.

## Use your own design

> Make a working copy of this design. Check its dimensions and compare thin features at two line widths. Show me the differences before changing the model. Stop before printing.

The [engineering workflow](AGENTS.md) keeps measured, derived and estimated values separate. Use the [quickstart](QUICKSTART.md) to enable live SolidCraft, select printer presets and configure Bambu MCP. Keep access codes out of chat and Git.

## Manual commands

- `python3 workflow.py init radio-v1` creates a fresh job and a local profile if absent. Verify local/profile.json against your hardware. Use a new job name per revision and plate.
- Keep CAD, photos, exports, screenshots, settings, physical results and review evidence under jobs/radio-v1/. Record plate as the sliced plate identifier. Store evidence paths relative to that directory.
- `python3 workflow.py hash jobs/radio-v1/part.gcode.3mf` prints the SHA-256 for review.json after inspection.
- `python3 workflow.py check radio-v1` checks recorded statuses, nonempty evidence files and slice identity. Review the evidence yourself. A changed design requires fresh verification even if the old slice still matches.

## Sharing

Run Git commands only from the development checkout. Commit workflow improvements and sanitized examples only. Keep real projects, credentials and printer-specific calibration local. Ignore rules do not protect secrets pasted into tracked files. Review staged changes before publishing. To share an updated offline copy run `git bundle create ../design-to-print.bundle --all` after reviewing history.

## Scope

This is an original workflow for the two MCPs. No third-party project code is bundled. Reference projects for future comparison include [print3d](https://github.com/mfranzon/print3d), [3d-printing-skill](https://github.com/TrillyD13/3d-printing-skill), [3d-printing](https://github.com/wilsonwaters/3d-printing) and [bambu-studio-ai](https://github.com/heyixuan2/bambu-studio-ai). Studio GUI review and physical calibration remain separate steps.

## Offline setup and calibration

Run from your workspace with Python 3.15 including SQLite. These offline commands use only the standard library. The optional visual preview has a separate environment.

```sh
python3 -m dtp setup
python3 -m dtp doctor
```

Setup creates missing directories and copies the example only when absent. Existing users can add process_preset to local/profile.json manually. Doctor reports availability at standard macOS paths, missing profile fields and a bundled BBL machine match. Custom presets and other platforms need manual verification. Doctor is informational and does not connect to either server. In Codex check version, documents and authorized read-only printer status separately. The repository skills are getting-started, solidcraft-review and bambu-slice-review.

After a physical trial run `python3 -m dtp record JOB FEATURE ORIENTATION NOMINAL_MM MEASURED_MM` with the matching active profile. Use quoted labels for feature and orientation. Run `python3 -m dtp history` to see private SQLite records and signed deviations. Each observation snapshots the six preset fields at entry time. Verify these match the actual trial. Earlier profile calibration arrays remain untouched. Back up local/ and jobs/ privately.

See the [roadmap](ROADMAP.md), [engineering procedure](docs/engineering-v1.md), [architecture](docs/architecture.md), [capabilities](docs/capabilities.md) and [source audit](docs/audit.md).

## Independent export comparison

For one binary STL body in unchanged CAD axes supply expected X Y Z extents, absolute linear tolerance, CAD volume and absolute volume tolerance. Example numbers below describe a synthetic 10 mm cube. Set tolerances from export accuracy and the brief.

```sh
python3 -m dtp mesh jobs/demo/cube.stl --size 10 10 10 --tolerance 0.01 --volume 1000 --volume-tolerance 1 > jobs/demo/mesh.json
```

Exit 0 means the listed comparisons succeeded, 1 reports mismatches and 2 indicates input errors. STL has no unit declaration. Confirm mm from the exporter. Exact shared edges must pair with opposite directions. The normal check tests positive alignment with winding. Signed volume assumes closed, nonintersecting faces. This screen expects one connected shell and holds the mesh in memory. It cannot certify a solid, detect all vertex problems or verify hole locations. Keep the broader mesh review pending until the remaining checks are complete.

## Slice review conventions

For Bambu Studio 3MF, use a positive **one-based** plate number in review.json. Plate 2 means Metadata/plate_2.gcode and MCP plate_index 1. The checker requires exactly one such member and an XY move containing an E word. It streams up to 1 GiB of uncompressed G-code with lines up to 64 KiB. This heuristic may reject other dialects or accept non-depositing moves. Legacy raw .gcode gets only the existing file and digest checks. No parser result proves extrusion or visual quality.

In Codex pass the explicit target bambu_model to inspect_print_file (p2s for the example), selected zero-based plate_index and include_preview when supported. Check the returned artifact digest against workflow.py hash. Capture layer-specific Studio Preview images separately and link them in the toolpaths report. Keep checks pending on missing evidence. The checker verifies neither the content of a report nor its freshness after CAD edits.

## Reversible CAD trials

On a copy, save a JSON object with three keys. Use the complete SolidCraft measure response with summary true for both `before` and `after`. For `trial` use the check_parameters response with summary true and report containing measure and errors. Select the same bodies throughout. Record parameter names, values and expected effects in the brief.

`python3 -m dtp trial jobs/demo/cad.json Block z 10 11 --tolerance 0.001` checks a change from 10 to 11 mm in Z extent with 0.001 mm tolerance. The utility checks unique names, closed positive solids, stable body set, rebuild errors, the selected extent and exact equality of restored body summaries. It deliberately flags numeric drift for investigation. Matching summaries cannot prove identical topology or preservation of individual features.

## Interface review for new jobs

Schema 2 starts with an undecided fit plan. Use `{"kind":"standalone","interfaces":[]}` only when there are no mating features. For a full part with even one mating interface, set fit_plan in review.json as in this example. Add one entry for every joint.

```json
{
  "kind": "assembly",
  "interfaces": [
    {
      "name": "locating pin",
      "scale": 1,
      "spec": "pin-spec.md",
      "dimensions": "resolved",
      "result": "passed",
      "observation": "pin-physical-trial.md"
    }
  ]
}
```

For the first test use kind `coupon` with name, scale and spec. The fit check for that job covers faithful reproduction of the intended test geometry. No prior trial is required. Keep every other review and permission step. For a full part, mark dimensions resolved only after verifying all fit-critical inputs. Mark passed only after a physical trial matching the interface and process. Copy its evidence into the current private job. A failed trial, guess or absent observation keeps the full review incomplete. Explicit user acceptance of risk can be documented in limitations, never converted into a passed trial or implicit dispatch approval.

The checker validates declarations and file presence. Reviewers must check coverage, source quality and correspondence to the actual print. Earlier reviews without schema or fit_plan retain legacy checks. Add schema 2 and fit_plan to reassess them on a new revision. CAD trial snapshots now require positive integer face counts for every body. Any change during a sweep needs investigation even if the body later restores.
