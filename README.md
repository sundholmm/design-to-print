<h1 align="center">Design to Print</h1>

<p align="center"><img width="144" src="docs/logo.png" alt="Design to Print logo"></p>

<p align="center">
  <a href="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml"><img src="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml/badge.svg" alt="Tests"></a>
</p>

**Describe your idea, watch it take shape in SolidCraft, say yes, and *beep beep*, your printer starts.** No CAD skills needed and no print settings to learn.

Design to Print lets Codex or Claude take a part from a description, sketch or photo to an editable CAD model and a reviewed slice. It is for people who 3D print parts that have to fit and work, and who would rather find the problem on screen than in a failed print.

![From the brief through SolidCraft, the Python checks, Bambu Studio and your review to the printer, with findings and trials leading back to a new revision](docs/architecture.svg)

## How it works

1. **Describe your idea.** Write in plain language and add photos or a sketch.

   > I want to make a part that mounts on existing hardware. Here are two photos. Ask me for the measurements you need, show me a measured model and a small test piece, and stop before printing.

2. **Measure what the picture shows.** The assistant sends back a picture with a lettered arrow for each size it needs, and explains every letter.

   ![Example with a wall plate from the front and the side. Arrow A marks the overall width, B the distance between the hole centres, C the hole diameter and D the plate thickness](docs/measure-example.svg)

   Copy the template, fill in the millimetres and send it back. Use `?` for anything you cannot measure.

   ```text
   A =

   B =

   C =

   D =
   ```

3. **Watch it being modeled.** Keep SolidCraft open and see the part appear step by step. Say what you want changed. The assistant first questions its own idea, compares simpler ones and works out which way to print the part so it does not split along its layers.
4. **See the checks.** The assistant looks for thin walls, overhangs and weak spots, chooses the print settings and checks the sliced result in Bambu Studio. You see the preview, print time, material use and any concerns. If a fit is uncertain, it offers a small test piece first.
5. **Say yes and it prints.** Nothing prints or heats until you approve.
6. **Tell it how the print went.** The assistant remembers what worked and what did not, and uses it for your next parts.

Every job is saved on your computer in `~/DesignToPrint/jobs/`, with the CAD model, print files and notes.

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
