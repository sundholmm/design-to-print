# Organizer case study

A tray can have three pockets in CAD and only one in the slicer. A different question arises when a divider needs to come out. The following studies check those outcomes separately.

![Illustrated divider correction](divider-loop.svg)

## A fixed divider that disappeared

The [design study](studies.md) calls for a 120 × 80 × 42 mm tray with a 40 mm middle opening and at least 35 mm on each side. The three openings need at least 110 mm in total. Four 3 mm walls would leave 108 mm. Four 2 mm walls leave 112 mm. The strategy keeps the 40 mm middle and allocates 36 mm on each side.

A separate [thin-divider trial](repair.md) deliberately varies the internal walls. SolidCraft exports the native model, STEP and STL. The checker measures the mesh, registers the editable project and slice against it, then looks for material along each wall on every pocket layer. A matched Studio trial reproduced three outcomes.

| Revision | Result from commanded paths |
|---|---|
| Baseline | Both dividers lost paths |
| Intermediate | Only two pocket layers still failed. A single preview could easily miss them |
| Revised | Both projected paths covered the sampled interior on every pocket layer |

The loop can use only the permitted thickness range and spare side clearance. The outside, floor, middle opening and side minima stay locked. It stops if the change is infeasible or introduces new gaps. The path test cannot establish bonding, finish or physical strength.

### Reproduce the checks

Run the synthetic regression without a printer after installing the preview dependencies. The fixture removes one path on layer 6 and another on layer 8. It checks recovery, preserved constraints, changed digests and an unchanged source. The second test replays those records and rejects a changed report.

```sh
local/preview-env/bin/python -m unittest tests.test_repair.FeedbackTests.test_recover tests.test_repair.FeedbackTests.test_saved_case
```

With your own completed [Studio tray jobs](repair.md), substitute the source names below. The optional mixed plate must be a completed job with a file inventory.

```sh
local/preview-env/bin/python -m dtp.case_study study-copy base intermediate corrected --plate combined
```

Read `jobs/study-copy/report.md` and `comparison.json`. The command rechecks the meshes, saved archives, placement and divider measurements. It requires the same Studio version, process, locked dimensions and pocket layer count across revisions. It records missing layer heights, warnings and open review items in a new private job. It never slices. Keep the originals for inspection.

## A removable divider that stays put

A fixed tray fails this brief even if every layer passes. The planner holds the build for interface measurements. A [full-scale coupon](slot.md) tested a flat 2 mm PLA blade in upright guides using a 0.4 mm nozzle and 0.20 mm layers.

| Nominal clearance per side | One physical trial, assessed by feel |
|---:|---|
| 0.00 mm | Blade would not enter |
| 0.05 mm | Held through ten insertions |
| 0.10 mm | Loose |
| 0.20 mm | Fell out |

The reported shared run took about 18 minutes versus about 32 minutes separately. The next trial should measure actual blade thickness, slot width and pull force before and after cycling. [Comparable observations](offline.md#learning-from-coupons) can guide a new coupon. No universal clearance follows from one sample.

## What remains open

Keep the full removable organizer pending. Record a scaled photo of the assembly, measured openings and tolerances, retention target, pull force, wear, surface marks, actual elapsed time and mass. Link those records to the exact printed revision and plate. Check the selected fit in the full organizer before drawing conclusions about alignment or durability.
