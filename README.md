<h1 align="center">Design to Print</h1>

<p align="center"><img width="144" src="docs/logo.png" alt="Design to Print logo"></p>

<p align="center">
  <a href="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml"><img src="https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml/badge.svg" alt="Tests"></a>
</p>

Design to Print lets Codex or Claude take a part from a description, sketch or photo to an editable CAD model and a reviewed slice. It is for people who 3D print parts that have to fit and work, and who would rather find the problem on screen than in a failed print.

You talk to your assistant in plain language.

> I want to make a part that mounts on existing hardware. Here are two photos. Ask me for the measurements you need, show me a measured model and a small test piece, and stop before printing.

The assistant asks for the measurements, builds the model in SolidCraft, checks it, slices it in Bambu Studio and shows you what it found. Nothing prints until you approve.

[![From the brief through SolidCraft, the Python checks, Bambu Studio and your review to the printer, with findings and trials leading back to a new revision](docs/architecture.svg)](docs/architecture.md)

[Why](#why) · [Quick start](#quick-start) · [How a job goes](#how-a-job-goes) · [Documentation](#documentation)

## Why

An AI assistant can draw a plausible part in minutes. Whether that part fits, prints cleanly and survives use is a different question, and every wrong answer costs hours of printing and a spool of filament.

Design to Print gives the assistant a procedure to follow and tools to check its own work.

- **It measures before it models.** The assistant asks for the sizes it needs with lettered pictures and one reply template. It does not guess mating dimensions from a photo.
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

The assistant reaches CAD, the slicer and the printer through three MCP servers. The installer shows each entry before it adds it to your client. Say yes to all three.

| Server | What the assistant does with it | Where it comes from |
|---|---|---|
| `solidcraft` | Builds, measures and exports the model | The command-line tool inside the SolidCraft app |
| `bambu-printer` | Slices, inspects the sliced file and reads printer status | [bambu-printer-mcp](https://github.com/DMontgomery40/bambu-printer-mcp), a third-party package the installer pins and starts with npx |
| `design-to-print` | Runs the review gate, the geometry screen and the other checks in this repository | `client_bridge.py` in your workspace |

To add a server later, preview the entry from your workspace and repeat the command with `--apply`. Clients are `codex`, `claude-code` and `claude-desktop`.

```sh
python3 -m dtp configure claude-code solidcraft
```

Restart your client afterwards. `python3 -m dtp doctor` lists the servers each client has under `configured_entries`. If a server is missing when you start a job, the assistant stops and points you to the setup step.

The printer server can control hardware. Read [its source](https://github.com/DMontgomery40/bambu-printer-mcp) before you enable it and keep tool approvals on in your client.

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

### Commands you will use

| Command | What it does |
|---|---|
| `python3 -m dtp doctor` | Shows what is installed, which servers each client has and whether Studio can export in this session |
| `python3 workflow.py init NAME` | Starts a new job |
| `python3 workflow.py preflight NAME` | Checks loads and print orientation before modeling |
| `python3 workflow.py design NAME` | Lists unresolved design findings before slicing |
| `python3 workflow.py check NAME` | Runs the final review before you approve a print |
| `python3 -m dtp lessons list` | Shows what earlier prints taught |
| `python3 -m dtp find-job FRAGMENT` | Finds earlier jobs by part of their name |

Your assistant runs the same checks through its tools, so you rarely need to type these yourself.

## Documentation

| Topic | Read |
|---|---|
| Apps, client setup and printer connection | [Setup guide](QUICKSTART.md) |
| How the assistant designs for a good print | [Print quality](docs/quality.md) |
| Loads, layer direction and print orientation | [Force and orientation review](docs/mechanics.md) |
| Six lessons for functional parts and where each is checked | [Engineering lessons](docs/lessons.md) |
| Thin walls, overhangs and build directions | [Geometry screen](docs/screen.md) |
| Photo measurements, tolerances, costs and shared plates | [Design and plate studies](docs/offline.md) |
| Workspace, updates, rollback and private files | [Workspace and privacy](docs/workspace.md) |
| Records, fit plans and snap interfaces | [Technical reference](docs/reference.md) |
| Components and trust boundaries | [Architecture](docs/architecture.md) |
| What comes next | [Roadmap](ROADMAP.md) |

The full procedure your assistant follows is in [AGENTS.md](AGENTS.md).

## Contributing and help

Report a problem or ask a question in [GitHub issues](https://github.com/sundholmm/design-to-print/issues). Leave out photos, measurements and printer details you want to keep private.

To work on the code, clone the repository and run the tests from its root.

```sh
python3 -m unittest -v
```

For the full suite including the visual comparisons, install the preview environment once.

```sh
./install.sh --previews
local/preview-env/bin/python -m unittest -v
```

Keep changes generic. A check or a stored learning describes a feature type and its conditions, never a named part. See [development checks](docs/workspace.md#development-checks).

## License

Released under the [MIT License](LICENSE).
