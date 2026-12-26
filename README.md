<h1 align="center">Design to Print</h1>

<p align="center"><img width="144" src="docs/logo.png" alt="Design to Print logo"></p>

<p align="center">
  <a href="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml"><img src="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml/badge.svg" alt="Tests"></a>
</p>

**Describe your idea, watch it take shape in SolidCraft, say yes, and *beep beep*, your printer starts.** No CAD skills needed and no print settings to learn.

Design to Print lets Codex or Claude take a part from a description, sketch or photo to an editable CAD model and a reviewed slice. It is for people who 3D print parts that have to fit and work, and who would rather find the problem on screen than in a failed print.

You talk to your assistant in plain language.

> I want to make a part that mounts on existing hardware. Here are two photos. Ask me for the measurements you need, show me a measured model and a small test piece, and stop before printing.

![From the brief through SolidCraft, the Python checks, Bambu Studio and your review to the printer, with findings and trials leading back to a new revision](docs/architecture.svg)

[What it feels like](#what-it-feels-like) · [Why](#why) · [Quick start](#quick-start) · [How a job goes](#how-a-job-goes) · [Updates and backup](#updates-and-backup)

## What it feels like

### Send photos, get a picture that shows what to measure

You do not have to work out which sizes matter. Send photos of your idea or the place it has to fit. The assistant answers with a picture that has a lettered arrow for each size it needs.

![Example with a wall plate from the front and the side. Arrow A marks the overall width, B the distance between the hole centres, C the hole diameter and D the plate thickness](docs/measure-example.svg)

| Letter | What to measure |
|---|---|
| A | Full width of the plate, from outer edge to outer edge |
| B | Centre of the left hole to the centre of the right hole |
| C | Width of one hole, from edge to edge |
| D | Thickness of the plate, from front to back |

It also gives you a template. Copy it, fill in the millimetres and send it back. Use `?` for anything you cannot measure.

```text
A =

B =

C =

D =
```

### Watch your idea being modeled

Keep SolidCraft open and watch the part appear step by step while the assistant builds it. Say what you want changed in plain language. To turn on the live view, see [SolidCraft in the setup guide](QUICKSTART.md#solidcraft).

### Say yes and it prints

The assistant chooses the print direction, layer height, walls, infill and supports for your part, printer and filament, then checks the result in Bambu Studio. You see the preview, the print time and any concerns. The printer starts only after you approve.

## Why

An AI assistant can draw a plausible part in minutes. Whether that part fits, prints cleanly and survives use is a different question, and every wrong answer costs hours of printing and a spool of filament.

Design to Print gives the assistant a procedure to follow and tools to check its own work.

- **It measures before it models.** It asks you for the sizes that matter and does not guess mating dimensions from a photo.
- **It plans the print before the shape.** Forces, bed face and print orientation are decided before CAD, because a part can slice cleanly and still split along its layers the first time it is used.
- **It shows evidence.** A check passes only with a measured model, a screened mesh or the actual sliced toolpaths behind it. Everything else stays pending and visible.
- **It learns across parts.** What a print teaches is stored by feature type, material and conditions, so a result from one part informs the next unrelated part. Say how a print went and the assistant saves it. You have nothing to fill in.
- **It argues against its own idea first.** Before modeling, the assistant asks whether the feature is needed at all, compares simpler alternatives and answers the objections to the idea it chose.
- **You stay in control.** Nothing prints, heats or changes an open design without your explicit approval. Your files stay on your computer.

## Quick start

### What you need

| Item | Used for |
|---|---|
| macOS, Git and Python 3.12 or newer with SQLite | Installer and all tools |
| Codex, Claude Code or Claude Desktop | The assistant that runs the workflow |
| [SolidCraft](https://solidcraft.io/download/) | Editable CAD |
| Bambu Studio | Slicing and toolpath review |
| Node 24 with npx | Runs the printer server |
| A Bambu Lab printer on your network | Live status and approved prints |

Install the apps and Node before you run the installer, so it can connect them.

### Install

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh
```

The installer creates a private workspace at `~/DesignToPrint` and walks you through the printer profile, the private printer connection and the tools for your client.

Then add the packages for the geometry screen and the visual comparisons.

```sh
cd ~/DesignToPrint
./install.sh --previews
```

### Connect the tools

The installer offers to connect your assistant to three tools. Say yes to all three.

| Tool | What the assistant does with it |
|---|---|
| `solidcraft` | Builds, measures and exports the model |
| `bambu-printer` | Slices, inspects the sliced file and reads printer status |
| `design-to-print` | Checks the design and the slice before you approve a print |

Restart your assistant afterwards. To add a tool you skipped, run `./install.sh` in `~/DesignToPrint` again. If one is missing when you start a job, the assistant stops and tells you which.

`bambu-printer` is a [third-party package](https://github.com/DMontgomery40/bambu-printer-mcp) that can control your printer. Review it before you connect it and keep tool approvals on in your assistant.

### Start your first part

Open the workspace in your client.

| Client | First step |
|---|---|
| Claude Code | Run `claude` in `~/DesignToPrint`, then `/getting-started` |
| Codex | Open `~/DesignToPrint` as a project and ask “Run getting started and show what is installed.” |
| Claude Desktop | Follow the [setup guide](QUICKSTART.md#4-connect-your-client) |

Then describe what you want to make. The system ships no sample parts, so the first job is your own.

The [setup guide](QUICKSTART.md) covers each step in detail: the apps, client configuration, the live SolidCraft connection and the printer connection.

## How a job goes

1. **Brief.** Describe what the part should do and where it fits. The assistant asks for the missing sizes in millimetres. Answer in one chat reply and use `?` for anything you cannot measure.
2. **Plan the print.** For a part that carries load, the assistant records the forces and compares print orientations before modeling. It flags what could go wrong during printing, installation and use. A decorative part needs only a one-line exemption.
3. **Model.** The assistant builds a parametric model in SolidCraft and measures it against the brief. Earlier revisions are kept so you can go back.
4. **Screen.** The exported mesh is checked for thin walls, sharp inside corners, overhangs and bed contact. Each finding needs a decision before review can pass.
5. **Slice and review.** You see the actual Bambu Studio toolpaths, print time, material use and warnings. For an uncertain fit the assistant offers a small test piece first.

Printing happens only when you approve that exact revision, plate, material and printer. When the assistant shows choices, take your time. It waits for your answer.

Each job keeps its brief, native CAD, STEP and STL files, slicer project, sliced file and review notes in `jobs/NAME/` in your workspace.

## Updates and backup

Close your assistant, then run this in the `design-to-print` folder you cloned.

```sh
git pull
./install.sh --update
```

Your parts and settings are not touched. They live only on your computer, so back up `jobs/` and `local/` in `~/DesignToPrint` yourself. Keep the backup private, because `local/` can hold your printer's access code.

## Help

Report a problem or ask a question in [GitHub issues](https://github.com/sundholmm/design-to-print/issues). Leave out photos, measurements and printer details you want to keep private.

## License

Released under the [MIT License](LICENSE).
