<h1 align="center">Design to Print</h1>

<p align="center">
  <img width="200" src="docs/logo.png" alt="Design to Print logo">
  <img width="420" src="docs/tagline-light.svg#gh-light-mode-only" alt="You bring the idea. Your AI assistant brings the expertise of a product designer, a mechanical designer and a 3D printing specialist.">
  <img width="420" src="docs/tagline-dark.svg#gh-dark-mode-only" alt="You bring the idea. Your AI assistant brings the expertise of a product designer, a mechanical designer and a 3D printing specialist.">
</p>

<p align="center">
  <a href="#features">Features</a> · <a href="#how-it-works">How it works</a> · <a href="#quick-start">Quick start</a> · <a href="QUICKSTART.md">Setup guide</a> · <a href="ROADMAP.md">Roadmap</a>
</p>

<p align="center">
  <a href="docs/quality.md"><img width="32%" src="examples/organizer/model.png" alt="Editable SolidCraft design of a desktop organizer"></a>
  <a href="docs/screen.md"><img width="32%" src="examples/bracket/model.png" alt="Angle bracket ready for a geometry check"></a>
  <a href="docs/engineering-v1.md"><img width="32%" src="examples/coupon/model.png" alt="Small test piece for checking real-world fit"></a>
</p>

<p align="center">
  <sub>Bundled examples, left to right: <a href="docs/quality.md">a desktop organizer planned for finish and function</a> · <a href="docs/screen.md">an angle bracket checked for thin walls and build direction</a> · <a href="docs/engineering-v1.md">a small test piece for checking real-world fit</a>. Click a picture to see how.</sub>
</p>

<p align="center"><strong>From a sketch, photo or description to an editable design you can inspect before printing.</strong></p>

## Features

- **✏️ Design in plain language.** Describe what you want to make, where it goes and how it should feel. Your assistant works out the CAD steps and asks for measurements that matter.
- **✨ Get a cleaner finish.** Plan which surfaces to show, where to hide seams and how to keep support marks away from visible details.
- **🔍 Catch problems early.** See thin walls, sharp corners and awkward overhangs. Compare ways to place a part on the bed before using filament.
- **🔁 Explore alternatives.** [Compare revisions](docs/improve.md) side by side, see what improved and keep the original.
- **📦 Keep the files.** Take the editable model, STEP and STL exports, slicer project and review notes with you. You decide when to print.

## How it works

![Codex or Claude coordinates SolidCraft, independent geometry checks and Bambu Studio. Findings feed back into revised designs before you review the result.](docs/architecture.svg)

[Explore the architecture](docs/architecture.md) · [See the checks in action](docs/screen.md) · [What works today](docs/capabilities.md)

## Quick start

**Try the demo on macOS with Git and Python 3.15.** No printer, CAD app or credentials required.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh --workspace "$HOME/DesignToPrint" --offline
cd ~/DesignToPrint
python3 -m dtp demo organizer
```

The demo prints the path to your first report.
To connect **Codex, Claude Code or Claude Desktop**, run `./install.sh` in `~/DesignToPrint` and follow the [setup guide](QUICKSTART.md). Add SolidCraft for editable CAD and Bambu Studio for slicing.

> **Try asking** “I have a sketch of something I want to make. Help me turn it into a design that fits, looks good and prints cleanly. Show me what you would change and why.”

<p align="center">
  <a href="docs/workspace.md">Updates &amp; privacy</a> · <a href="docs/reference.md">Technical reference</a> · <a href="docs/detail-study.md">Print experiments</a> · <a href="docs/audit.md">Credits</a>
</p>
