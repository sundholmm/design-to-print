<h1 align="center">Design to Print</h1>

<p align="center"><img width="200" src="docs/logo.png" alt="Design to Print logo"></p>

<p align="center">
  <strong>You bring the idea.</strong><br>
  Your AI assistant brings the expertise of a product designer, a mechanical designer and a 3D printing specialist.
</p>

<p align="center">
  <a href="#features">Features</a> · <a href="#offline-design-tools">Offline tools</a> · <a href="#one-plate-different-settings">Mixed plates</a> · <a href="#how-it-works">How it works</a> · <a href="#quick-start">Quick start</a> · <a href="QUICKSTART.md">Setup guide</a> · <a href="ROADMAP.md">Roadmap</a>
</p>

<p align="center"><strong>From a sketch, photo or description to an editable design you can inspect before printing.</strong></p>

## Features

- **✏️ Design in plain language.** Describe what you want to make, where it goes and how it should feel. Your assistant works out the CAD steps and asks for measurements that matter.
- **✨ Get a cleaner finish.** Plan which surfaces to show, where to hide seams and how to keep support marks away from visible details.
- **🔍 Catch problems early.** See thin walls, sharp corners and awkward overhangs. Compare ways to place a part on the bed before using filament.
- **🔁 Explore alternatives.** [Compare revisions](docs/improve.md) side by side, see what improved and keep the original.
- **📦 Keep the files.** Take the editable model, STEP and STL exports, slicer project and review notes with you. You decide when to print.

## Offline design tools

The assistant keeps working through agreed steps. At a decision or handoff, it offers next actions using your client's buttons where supported, with numbered choices as a fallback.

- [Measure an annotated photo](docs/offline.md#photo-measurements) against a known rectangle and overlay a model section.
- [Explore parametric parts](docs/offline.md#parametric-bodies-and-fit) including enclosures, sliding and snap joints, mounting brackets, adapter plates and cable combs. Compare radii, usable space, material, fit tolerances and estimated bending.
- [Compare print time, material and cost](docs/offline.md#engineering-calculations) using saved slices. [Rotate sampled toolpaths](docs/offline.md#regression-and-visualization) and inspect unsupported spans. For supported trays with first-layer gaps, [try concentric bottom fill](docs/repair.md#optional-bottom-fill-trial) on a separate copy.
- [Mix object settings](docs/offline.md#mixed-processes-on-one-plate) on a shared plate. Check each object's actual layer increments, wall samples and ironing commands.
- [Plan AMS 2 Pro drying](docs/offline.md#ams-2-pro) with a four-slot snapshot. Check grade, spool limits and storage. Air humidity alone cannot establish filament moisture.
- [Run the offline benchmark](docs/offline.md#regression-and-visualization) with 60 briefs and optional CAD and slicing stages. On macOS, the exporter blocks Studio launches inside the restricted Codex sandbox to prevent graphics startup crashes.

## Start with the outcome

> “I need a three-pocket tray for a 120 × 80 mm space. The middle needs 40 mm of clear width, each side needs 35 mm, and the tray should be 42 mm tall.”

The assistant can compare divider layouts, explain which constraints rule out a design and check the openings in a new CAD export. In this example, four 3 mm walls would leave the pockets 2 mm short. Four 2 mm walls leave room for a 40 mm middle and two 36 mm sides. The assistant still needs to check the material, finish and print settings before recommending a print.

The [design study](docs/studies.md) also supports round and square desk cups. It works from the first idea, with no print history required. The additional part families use explicit parameters. Custom interfaces still need measurements and trials. The [layer review](docs/layers.md) shows where a supported Studio slice commands extrusion and flags potential problems on important surfaces.

For rectangular bases, layer review separates planned first-layer compensation from unexplained gaps. It also checks the position and surrounding lines of T65535 against the project end program.

## One plate, different settings

> “Keep the fine detail on the guide and give the blade an extra wall. Can they share a plate? Show me the paths before printing.”

In a two-part Bambu Studio test, both objects shared a 0.20 mm first layer. The exported G-code showed different settings on subsequent layers.

| Part | Layer increment after layer one | Walls sampled on layer two | Ironing paths |
|---|---:|---:|---|
| Guide | 0.12 mm | 3 | Present |
| Blade | 0.20 mm | 4 | Absent |

The [mixed-plate workflow](docs/offline.md#mixed-processes-on-one-plate) checks each object's placement, layer sequence and ironing commands. Wall counts come from a single cross-section. Review seams, infill, shell thickness and the combined plate before printing.

With the printer busy, you can prepare an editable project with `--prepare-only` or recheck a completed mixed job with `--replay`. Both work without opening Studio or contacting the printer.

## How it works

![Codex or Claude coordinates SolidCraft, independent geometry checks and Bambu Studio. For supported trays, a missing divider path can trigger a CAD revision, a fresh slice and another layer check before your review.](docs/architecture.svg)

**When a divider disappears in the slice**, the [tray correction loop](docs/repair.md) can widen it within an allowed range, rebuild the model and slice again with the same settings. It checks every pocket layer and preserves the outside dimensions, middle opening and minimum side clearances. If there is no room, it stops and explains why. You still review the result before printing.

**For removable dividers**, a [full-scale coupon study](docs/slot.md) checks a blade and guide, then rebuilds and slices three clearances from 0.05 to 0.15 mm per side. A second command slices the chosen guides together on one checked plate, so a fit trial needs one print. The commands keep physical retention pending. Both correction loops check the bed dimensions and machine start and end code against installed presets.

[Explore the architecture](docs/architecture.md) · [See the checks in action](docs/screen.md) · [What works today](docs/capabilities.md)

**Planned support.** The [OrcaSlicer native MCP pilot](docs/orcaslicer.md) targets stable 2.6.0. Bambu Studio remains the current slicer. The [Windows plan](docs/windows.md) starts with offline checks and includes a developer smoke test. The daily workspace installer still targets macOS.

## Quick start

**Try the demo on macOS with Git and Python 3.15.** No printer, CAD app or credentials required.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh --workspace "$HOME/DesignToPrint" --offline
cd ~/DesignToPrint
python3 -m dtp demo organizer
```

The demo prints the path to your first report. To try the planning tools in the same workspace, run these commands without a printer or CAD app.

```sh
python3 -m dtp.forms case-study --payload 52 24 15 --radii 0 5 8
python3 -m dtp.benchmark
```

The first command compares three corner radii for a case and lid. A 5 mm radius leaves room for the payload. An 8 mm radius cuts into its corners. See `jobs/case-study/options.json` for the measurements. Use a fresh study name when repeating the command.

The benchmark checks 60 sample briefs. It expects 20 feasible plans, 20 infeasible designs and 20 requests for clarification. [Optional build and slice stages](docs/offline.md#regression-and-visualization) check the resulting geometry and tray toolpaths. Physical fit and strength still need trials.

To connect **Codex, Claude Code or Claude Desktop**, run `./install.sh` in `~/DesignToPrint` and follow the [setup guide](QUICKSTART.md). Add SolidCraft for editable CAD and Bambu Studio for slicing.

> **Try asking** “I have a sketch of something I want to make. Help me turn it into a design that fits, looks good and prints cleanly. Show me what you would change and why.”

## Development

Run `python3 -m unittest` from the repository root to discover the [tests](tests/). See [workspace verification](docs/workspace.md) for the full suite with optional dependencies.

<p align="center">
  <a href="docs/workspace.md">Updates &amp; privacy</a> · <a href="docs/reference.md">Technical reference</a> · <a href="docs/detail-study.md">Print experiments</a> · <a href="docs/audit.md">Credits</a>
</p>
