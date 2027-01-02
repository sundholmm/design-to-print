---
name: solidcraft-review
description: Inspect or develop a parametric SolidCraft revision in this checkout, including photo-based briefs, native copy handling and independent STL comparisons.
---

Follow AGENTS.md from the checkout root and docs/engineering-v1.md. Run python3 -m dtp doctor and initialize a unique revision with workflow.py init. Record assumptions in the job brief. For any loaded feature follow docs/mechanics.md first. Record loads, local tensile axes and compared poses, then run workflow.py preflight before modeling. Build exploratory geometry only when the record says so.

Read SolidCraft skill_reference for solidcraft-modeling, inspect documents and inspect_design. If working from a saved design, check for unsaved edits before copying. Use a separate tab and verify the copy path, including any staging in MCP scratch. Never redirect a save on the original tab. If unsaved changes cannot be copied safely, pause model edits and report them.

For a sheet metal job read skill_reference for solidcraft-sheetmetal and follow docs/sheet-metal.md. Poses, meshes and print checks do not apply.

Predict the next body's dimensions and volume change, then measure after each operation. Inspect cylindrical faces for axes and radius. Test a parameter on the copy, restore and compare every affected body. Keep expected dimensions separate from observed CAD. Capture matched views, native, STEP and individual binary STL exports under the job.

Measure root thickness, width, radius and bend length on the actual sections and the opening and hook span for each snap, plus the distances from the root to the contact point and to the free tip and the room at each. Bind each exported mesh and its pose in the mechanics record, run python3 -m dtp mechanics report and workflow.py design, and show the pose table and load diagram before a design decision. Never treat geometric clearance as elastic capacity.

Run python3 -m dtp mesh --help for the independent comparison. Attach its JSON and explain discrepancies, missing inputs and remaining physical checks. Never auto-repair a failed export.
