# Design to Print

**You bring the idea. Your AI assistant brings the expertise of a product designer, a mechanical designer and a 3D printing specialist.**

Start with a description, a sketch or a photo. Tell the assistant what the object needs to do, what it should look like and where it has to fit. You can leave the CAD commands, wall thickness and slicer settings to the assistant.

> “Make a desk organizer that fits in 120 × 80 mm. I need three pockets, each at least 35 mm wide. Keep the front clean.”

In the [organizer pilot](docs/redesign.md), the assistant caught a 28 mm opening, moved each divider 3.5 mm and measured the new export. All three pockets fit the brief. When the available space shrank to 115 mm, it explained why the design needed 2 mm more.

| ✏️ Design for everyday use | 📐 Check the fit | 🔍 Find trouble before printing |
|---|---|---|
| ![SolidCraft render of a three-pen holder](examples/organizer/model.png) | ![SolidCraft render of a gauge with three test bores](examples/coupon/model.png) | ![SolidCraft render of an angle bracket with two mounting holes](examples/bracket/model.png) |
| [Pen holder](examples/organizer/brief.md) · Plan the shape, openings and visible faces. | [Fit gauge](examples/coupon/brief.md) · Try a small sample before making the whole part. | [Bracket](examples/bracket/brief.md) · Compare orientations and inspect weak points. |

**See what a simple rotation changes.** On this bracket, one orientation leaves a large horizontal face hanging in the air. The assistant shows where to look, compares six ways to place the part and suggests which one to check in the slicer first.

![Generated bracket review showing sampled thickness, the exposed underside in red and six possible build directions](examples/bracket/screen.png)

The images above come from bundled SolidCraft examples and their exported geometry. The assistant can screen other closed STL models too. Automatic divider correction is specific to the rectangular organizer. Fit, finish and strength still need physical checks.

[Quickstart](QUICKSTART.md) · [What works today](docs/capabilities.md) · [Roadmap](ROADMAP.md)

## 🚀 Try it on your Mac

**You need Git and Python 3.15 with SQLite.** The first demo works without a printer, CAD app or credentials. In Terminal, run the following commands.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh --workspace "$HOME/DesignToPrint" --offline
cd ~/DesignToPrint
python3 -m dtp demo organizer
```

Look for **`mesh_pass: true`** and **`print_ready: false`**. Open the reported file to see the measurements. The demo checks a saved model and never sends a print.

### Choose how to work

Use **`~/DesignToPrint`** for your designs. Run `./install.sh` there to open the setup wizard. Skip any optional step with Return.

| Your assistant | Start here |
|---|---|
| Codex | Open the workspace as a project and ask “Run the getting-started demo and show me the result.” |
| Claude Code | Run `claude` in the workspace, then `/getting-started`. |
| Claude Desktop | In the wizard add the **design-to-print** server for Claude Desktop. Restart Claude and ask it to run the organizer demo. |

### Add only the tools you need

- **Visual checks** · Run `./install.sh --previews` in your workspace. Then ask “Run the bracket demo and show me which side to print on.” [Read the geometry report](docs/screen.md).
- **Editable models** · Install SolidCraft and follow the [CAD setup](QUICKSTART.md#3-try-editable-cad-or-visual-comparisons). Try the [organizer revision](docs/redesign.md) with the preview tools installed.
- **Slicing and printer access** · Follow the [Bambu setup](QUICKSTART.md#4-optional-printer-connection) for your exact equipment. Printing requires separate approval for the selected revision, plate, material and printer.

Already installed? Run `./install.sh --update` from the original **Git checkout**, then restart your client. [Updates, private files and rollback](docs/workspace.md)

## Bring your own idea

> “Here's my headphone stand sketch. I want a smooth front and a sturdy base. Tell me which dimensions matter, show me the trade-offs and stop before printing.”

The [quality planner](docs/quality.md) helps the assistant choose surfaces to protect, seams to hide and alternatives to test. A design job can include editable CAD, STEP, STL, a slicer project and a report showing what was measured and what remains uncertain. Keep personal files in `jobs/` and settings in `local/`. Never paste credentials into chat.

## Go deeper

<details>
<summary>Compare a geometric prediction with actual sliced lettering-scale details</summary>

## See what changes before printing

The `detail` demo has nine fins from 0.20 to 0.60 mm wide. The comparison below comes from an actual XY section of its exported mesh. Red marks material a circular line footprint cannot cover while staying inside the outline.

![Three geometric comparisons of thin fins at two line widths and a positive outline offset](examples/detail/comparison.png)

The 0.42 mm footprint flags five fins. At 0.32 mm it flags three. Growing the outline also changes clearances. These are geometric estimates. Inspect actual G-code before deciding what will print. [Reproduce this image](docs/previews.md) or inspect the [measurements](examples/detail/comparison.json).

### What survived slicing?

![Middle layer from eight Studio slices of the nine-fin gauge, with G-code paths over the STL](examples/detail/toolpaths.png)

With a P2S profile, a 0.4 mm nozzle and 0.20 mm layers, Classic retained four or six fins as predicted. Arachne retained all nine at three probe positions across all ten layers. At 65% minimum bead width, Studio annotated a 0.303 mm path for the 0.200 mm fin. That extra width could narrow gaps in lettering. These are slicer results. No physical widths were measured.

[Run the experiment or compare saved slices](docs/experiments.md). The report keeps warnings visible, including the T65535 processor error observed in these slices. It never grants print approval.

</details>

<details>
<summary>Technical reference for jobs, calibration, mesh checks, slices and fit reviews</summary>

### Manual commands

- `python3 workflow.py init radio-v1` creates a fresh job and a local profile if absent. Verify local/profile.json against your hardware. Use a new job name per revision and plate.
- Keep CAD, photos, exports, screenshots, settings, physical results and review evidence under jobs/radio-v1/. Record plate as the sliced plate identifier. Store evidence paths relative to that directory.
- `python3 workflow.py hash jobs/radio-v1/part.gcode.3mf` prints the SHA-256 for review.json after inspection.
- `python3 workflow.py check radio-v1` checks recorded statuses, nonempty evidence files and slice identity. Review the evidence yourself. A changed design requires fresh verification even if the old slice still matches.

### Sharing

Run Git commands only from the development checkout. Commit workflow improvements and sanitized examples only. Keep real projects, credentials and printer-specific calibration local. Ignore rules do not protect secrets pasted into tracked files. Review staged changes before publishing. To share an updated offline copy run `git bundle create ../design-to-print.bundle --all` after reviewing history.

### Offline setup and calibration

Run from your workspace with Python 3.15 including SQLite. These offline commands use only the standard library. The optional visual preview has a separate environment.

```sh
python3 -m dtp setup
python3 -m dtp doctor
```

Setup creates missing directories and copies the example only when absent. Existing users can add process_preset to local/profile.json manually. Doctor reports availability at standard macOS paths, missing profile fields and a bundled BBL machine match. Custom presets and other platforms need manual verification. Doctor is informational and does not connect to either server. In Codex check version, documents and authorized read-only printer status separately. The repository skills are getting-started, solidcraft-review and bambu-slice-review.

After a physical trial run `python3 -m dtp record JOB FEATURE ORIENTATION NOMINAL_MM MEASURED_MM` with the matching active profile. Use quoted labels for feature and orientation. Run `python3 -m dtp history` to see private SQLite records and signed deviations. Each observation snapshots the six preset fields at entry time. Verify these match the actual trial. Earlier profile calibration arrays remain untouched. Back up local/ and jobs/ privately.

See the [roadmap](ROADMAP.md), [engineering procedure](docs/engineering-v1.md), [architecture](docs/architecture.md), [capabilities](docs/capabilities.md) and [source audit](docs/audit.md).

### Independent export comparison

For one binary STL body in unchanged CAD axes supply expected X Y Z extents, absolute linear tolerance, CAD volume and absolute volume tolerance. Example numbers below describe a synthetic 10 mm cube. Set tolerances from export accuracy and the brief.

```sh
python3 -m dtp mesh jobs/demo/cube.stl --size 10 10 10 --tolerance 0.01 --volume 1000 --volume-tolerance 1 > jobs/demo/mesh.json
```

Exit 0 means the listed comparisons succeeded, 1 reports mismatches and 2 indicates input errors. STL has no unit declaration. Confirm mm from the exporter. Exact shared edges must pair with opposite directions. The normal check tests positive alignment with winding. Signed volume assumes closed, nonintersecting faces. This screen expects one connected shell and holds the mesh in memory. It cannot certify a solid, detect all vertex problems or verify hole locations. Keep the broader mesh review pending until the remaining checks are complete.

### Slice review conventions

For Bambu Studio 3MF, use a positive **one-based** plate number in review.json. Plate 2 means Metadata/plate_2.gcode and MCP plate_index 1. The checker requires exactly one such member and an XY move containing an E word. It streams up to 1 GiB of uncompressed G-code with lines up to 64 KiB. This heuristic may reject other dialects or accept non-depositing moves. Legacy raw .gcode gets only the existing file and digest checks. No parser result proves extrusion or visual quality.

In Codex pass the explicit target bambu_model to inspect_print_file (p2s for the example), selected zero-based plate_index and include_preview when supported. Check the returned artifact digest against workflow.py hash. Capture layer-specific Studio Preview images separately and link them in the toolpaths report. Keep checks pending on missing evidence. The checker verifies neither the content of a report nor its freshness after CAD edits.

### Reversible CAD trials

On a copy, save a JSON object with three keys. Use the complete SolidCraft measure response with summary true for both `before` and `after`. For `trial` use the check_parameters response with summary true and report containing measure and errors. Select the same bodies throughout. Record parameter names, values and expected effects in the brief.

`python3 -m dtp trial jobs/demo/cad.json Block z 10 11 --tolerance 0.001` checks a change from 10 to 11 mm in Z extent with 0.001 mm tolerance. The utility checks unique names, closed positive solids, stable body set, rebuild errors, the selected extent and exact equality of restored body summaries. It deliberately flags numeric drift for investigation. Matching summaries cannot prove identical topology or preservation of individual features.

### Interface review for new jobs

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

</details>

### Project resources

[Engineering workflow](AGENTS.md) · [Architecture](docs/architecture.md) · [Source audit and acknowledgements](docs/audit.md) · [Calibration and verification plans](docs/engineering-plan.md)
