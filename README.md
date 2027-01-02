<div align="center">

<img width="128" src="docs/logo.png" alt="Design to Print logo">

# Design to Print

**Describe a part. Watch it being modeled. Say yes. *Beep beep*, your printer starts.**

No CAD skills needed. No print settings to learn.

[![Tests](https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml/badge.svg)](https://github.com/sundholmm/design-to-print/actions/workflows/offline.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)
![Runs on macOS](https://img.shields.io/badge/runs%20on-macOS-555?logo=apple&logoColor=white)
![Printer: Bambu Lab](https://img.shields.io/badge/printer-Bambu%20Lab-00ae42)
![Works with Claude and Codex](https://img.shields.io/badge/works%20with-Claude%20%C2%B7%20Codex-d97757)

</div>

![From an idea to a printed part in five steps: describe, measure, watch, say yes, beep beep](docs/overview.svg)

**Design to Print turns Claude or Codex into your own CAD designer and print technician.** It is a free, open-source add-on that connects your AI assistant to SolidCraft (a CAD app), Bambu Studio (the slicer) and your Bambu Lab printer. It also gives the assistant a procedure and checks for making parts that fit, print cleanly and hold up in use.

It is for hobbyists who want a part that works, without learning CAD and slicing first.

## ✨ How it works

1. **Describe your idea.** Write what you need in plain language and add photos or a sketch.

   > I want to make a part that mounts on existing hardware. Here are two photos. Ask me for the measurements you need, show me a measured model and a small test piece, and stop before printing.

2. **Measure what the picture shows.** You do not have to work out which sizes matter. The assistant sends back a picture with a lettered arrow for each size it needs, and explains every letter.

   ![Example with a wall plate from the front and the side. Arrow A marks the overall width, B the distance between the hole centres, C the hole diameter and D the plate thickness](docs/measure-example.svg)

   Copy the template it gives you, fill in the millimetres and send it back. Use `?` for anything you cannot measure.

   ```text
   A =

   B =

   C =

   D =
   ```

3. **Watch it being modeled.** Keep SolidCraft open and the part appears step by step. Ask for changes in plain language and the model follows.

   <img width="800" src="docs/modeling-example.gif" alt="Animation of a part being modeled. Four measurements become a plate with rounded corners. A hook is drawn from the side, pulled into a solid and blended into the plate, and two screw holes are added. Then the hook grows longer and a second hook appears on request, and the finished part turns around">

   *Example, shown faster than real time: a wall hook built from the four measurements above, then changed by asking.*

   Before it models, the assistant argues against its own idea, compares simpler ones and decides which way the part should lie on the printer bed, so it does not split along its layers in use. You end up with a real CAD model that you can edit.

4. **Say yes.** The assistant picks the print settings for your printer and filament and slices the part in Bambu Studio. It checks the model and the sliced result for thin walls, overhangs, weak spots, and seams or supports on visible faces. You see the preview, the print time, the material use and anything it is unsure about. If a fit is uncertain, it offers a small test piece first.

   <img width="720" src="docs/screen-example.png" alt="A check report with the wall thickness on each face, the underside that would need support and a table that compares six ways to place the part on the bed">

   *One of the checks: wall thickness and the best way to place the part on the bed.*

5. ***Beep beep.*** Your printer starts, and only because you approved that exact part. Afterwards, tell the assistant how the print turned out. It remembers what worked and what did not, and uses that for your next parts.

Every part is saved on your Mac in `~/DesignToPrint/jobs/`, with the CAD model, STEP and STL files, the sliced print file and the notes.

## 🚀 Try it

### What you need

| You need | What it is for |
|---|---|
| A Mac | Runs the apps and the installer. Windows and Linux are not supported yet |
| A Bambu Lab printer on your home network | It prints the parts |
| [Claude Code](https://claude.com/claude-code), [Claude Desktop](https://claude.com/download) or [Codex](https://openai.com/codex/) | The AI assistant you talk to |
| [SolidCraft](https://solidcraft.io/download/) | The CAD app where your part is modeled |
| [Bambu Studio](https://bambulab.com/en/download/studio) | Bambu Lab's slicer, which turns the model into instructions for the printer |

The installer also needs Git, Python 3.12 or newer and Node. If you have [Homebrew](https://brew.sh), it offers to add a missing Python or Node for you.

### 1. Get the apps ready

1. Install SolidCraft and Bambu Studio. Put SolidCraft in your Applications folder.
2. In Bambu Studio, choose your printer, nozzle, plate and filament, as you would for any print.
3. In SolidCraft, turn on **Let AI agents connect**. You find it in Preferences → Assistant → Agents through MCP. This is what lets you watch the modeling live. Note the port number SolidCraft uses, normally 27878, because the installer asks for it.

### 2. Run the installer

Open the Terminal app and run this.

```sh
git clone https://github.com/sundholmm/design-to-print.git
cd design-to-print
./install.sh
```

The installer creates your private folder `~/DesignToPrint` and then asks yes or no questions.

- It asks for your printer model and for the nozzle, plate, filament and process names as Bambu Studio shows them.
- It connects your assistant to three tools: `solidcraft`, `bambu-printer` and `design-to-print`. It shows each change first. Say yes to all three for the assistant you use.
- When it asks for the SolidCraft port, type the number from step 1. If you leave it empty, the part is modeled in the background and you cannot watch.

Then add the picture-based checks.

```sh
cd ~/DesignToPrint
./install.sh --previews
```

> [!IMPORTANT]
> **Before you connect the printer**
> - The assistant reaches the printer through its LAN mode. On a P2S that means turning on LAN Only and Developer Mode, which switches off Bambu's cloud features and the Bambu Handy app. The [setup guide](QUICKSTART.md#3-set-up-the-printer) has the details.
> - `bambu-printer` is a [third-party package](https://github.com/DMontgomery40/bambu-printer-mcp) that can control your printer. Look it over first, and keep tool approvals switched on in your assistant.
> - The printer step is optional. If you skip it, the assistant cannot see or start your printer, and you print the finished file yourself from Bambu Studio.

### 3. Make your first part

Restart your assistant and open `~/DesignToPrint` in it.

| Assistant | First step |
|---|---|
| Claude Code | Run `claude` in `~/DesignToPrint`, allow the three tools when it asks, then type `/getting-started` |
| Codex | Open `~/DesignToPrint` as a project and ask “Run getting started and show what is installed.” |
| Claude Desktop | Ask “Read dtp_guide, run dtp_doctor and show what is installed.” |

The assistant tells you if anything is still missing. Then describe what you want to make.

Stuck? The [setup guide](QUICKSTART.md) goes through every step in detail.

## ❓ Questions

<details>
<summary><b>Do I need to know CAD or print settings?</b></summary>

No. You describe the part and answer questions about sizes. The assistant does the CAD and chooses the layer height, walls, infill, supports and the way the part lies on the bed. You can still open the model in SolidCraft or the print in Bambu Studio and change anything yourself.

</details>

<details>
<summary><b>Will it print without asking me?</b></summary>

No. Nothing prints, heats or dries filament until you approve that exact part, plate, material and printer. An earlier “ok” in the chat does not count, and it does not interrupt a running print unless you tell it to. As a second safety net, keep tool approvals switched on in your assistant, so the app asks you before each printer command.

</details>

<details>
<summary><b>What kind of parts is it good for?</b></summary>

Parts that have to fit and work: things that mount on something you already have, carry a load, or clip, snap and slide. For those it measures first, plans for strength and offers a small test piece before the full print. Decorative parts work too and skip the strength planning.

</details>

<details>
<summary><b>Can it make sheet metal parts too?</b></summary>

Yes, for parts that an online shop cuts and bends from flat sheet. You describe and measure the part in the same way, and it is modeled in SolidCraft. Instead of slicing, the assistant checks the bends, holes and flanges against the shop's published limits and tells you what passes, what fails and what the shop does not say. You get a STEP file to send to the shop.

Stamped ribs and other pressed shapes can be modeled too, but the shop has to confirm that it can press them. The assistant marks them as unknown until it does. An instant price on the shop's website is not a confirmation.

It knows the limits of one shop so far, JLCCNC. It does not check how much load the bent part can carry. It never uploads or orders anything unless you approve it, and the shop's own file review and price are final.

</details>

<details>
<summary><b>What if the part does not fit or breaks?</b></summary>

Tell the assistant what happened. It records the facts, fixes the design in a new revision and keeps the lesson for later parts, so a similar feature on a different part gets checked against it. It cannot promise a perfect first print. That is why it offers small test pieces for fits it is unsure about.

</details>

<details>
<summary><b>Which printers work?</b></summary>

Bambu Lab printers. The installer accepts the P1P, P1S, P2S, X1C, X1E, A1, A1 mini, H2S, H2D, H2D Pro, H2C and X2D. The setup guide is written for the P2S, and the printer settings can differ on other models.

</details>

<details>
<summary><b>Does it work on Windows or Linux?</b></summary>

Not yet. The installer and the connections to the apps are made for macOS.

</details>

<details>
<summary><b>What does it cost?</b></summary>

Design to Print is free and open source under the MIT License. You bring your own Claude or Codex account, SolidCraft and Bambu Studio.

</details>

<details>
<summary><b>Where are my files, and who can see them?</b></summary>

Everything is stored on your Mac in `~/DesignToPrint`, with your parts in `jobs/` and your printer settings in `local/`. Design to Print has no account and no cloud service, and it collects nothing. Your AI assistant sees what you show it in the chat, the same as in any other chat with it.

Your printer's access code is typed into the installer, never into the chat. It is saved unencrypted in a file that only your user account can read.

</details>

<details>
<summary><b>How do I update or back up?</b></summary>

To update, close your assistant and run this in the `design-to-print` folder you cloned.

```sh
git pull
./install.sh --update
```

Your parts and settings are not touched. To back up, copy `jobs/` and `local/` from `~/DesignToPrint` to a private place, because `local/` can hold your printer's access code.

</details>

<details>
<summary><b>What is it under the hood?</b></summary>

Three things: instructions that the assistant follows, Python tools that check its work, and an installer. The assistant reaches the apps through three connections, called MCP servers: `solidcraft` for CAD, `bambu-printer` for slicing and the printer, and `design-to-print` for the checks.

</details>

## 💬 Help

Something not working or unclear? [Open an issue](https://github.com/sundholmm/design-to-print/issues). Leave out photos, measurements and printer details you want to keep private.

Released under the [MIT License](LICENSE).
