# Where should this part sit on the bed?

Ask the assistant to **screen my STL, show me the thin areas and compare build directions**. Start with one closed binary STL in mm per body under a private job. Use the actual design minimum if specified. If that value is unknown, the tool reports sampled distances and leaves the decision open.

![Bracket geometry review](../examples/bracket/screen.png)

The bracket's wide base is a promising first orientation. With +Z up the model has about 1,113 mm² of flat contact. Turning it to −Y up reduces that to 192 mm² and puts a large horizontal face over empty space. The screen also locates the sharp inside corner and reduced material through the mounting holes. Review these features against the actual fasteners and loading before proposing a fillet, gusset or larger section. A mounting surface may have to remain flat.

## Try it

In the personal workspace run `./install.sh --previews` once. The local assistant tool is `dtp_screen`. For a terminal demo use the job name returned by the first command in the second.

```sh
python3 -m dtp demo bracket
local/preview-env/bin/python -m dtp.screen demo-bracket-001
```

The optional arguments below use the same names on the command line and in the client. For instance, to explore the nine-fin example with an assumed extrusion width, run `python3 -m dtp demo detail` followed by `local/preview-env/bin/python -m dtp.screen demo-detail-001 --line 0.42` with the returned job name.

| Argument | Meaning |
|---|---|
| `file` | Job-local filename, default `model.stl`. No paths or links |
| `minimum` | Design thickness threshold in mm, applied to all sampled surfaces |
| `line` | Assumed line width in mm for vertical wall faces in the original +Z orientation. Check actual slice paths, especially for variable widths |
| `angle` | Optional warning angle from vertical in degrees. Only steeper downward faces above the bed count toward the first overhang comparison |
| `spacing` | Square root of maximum triangle patch area in mm, default 2. Try a smaller value for refinement. Long narrow triangles can exceed this in length |
| `up` | Extra build direction expressed in original model axes, such as `--up 1 0 1` |
| `tension` | Known principal tensile direction in model axes. Use only if justified by a load case. This gives layer alignment first priority |
| `crosscheck` | Require Trimesh, SciPy and Manifold3D to agree with the built-in verifier. Needs `./install.sh --engineering`. See [independent mesh checks](#independent-mesh-checks) |

Record the source of any process limits or load assumptions in the job brief. No hardcoded machine, material or bridge limit is applied. Output goes into a fresh `screen-*` directory. No CAD or STL edits, slicing, workflow passes or printer commands occur.

## Reading the evidence

- **Thickness.** For each triangle or subdivided patch, cast a ray from its centroid through the material along the inward geometric normal. A bounding box tree narrows the search. Stop at the first positive hit. Reject ambiguous exits, including incidence more than 60° away from the outgoing normal. Never substitute a later hit across an air gap. Keep unknown samples separate. Compare the minimum with a coarser run at twice the area scale. The surface area under a threshold sums patch weights and may count both sides of a wall. It is an estimate. Use [cross sections](previews.md) and CAD to investigate tips, holes and narrow regions.
- **Weak-point candidates.** Highlight re-entrant edges turning at least 45° and compare 41 equally spaced cross sections on each model axis. Report the deepest dip at least 20% below the smaller peak on either side. These are review heuristics. Decorative grooves, individual triangle edges and intended holes can trigger them. Short or off-axis weaknesses can be missed. No load capacity or safety factor follows from these measurements.
- **Overhangs.** A vertical wall reads 0° and a horizontal underside 90°. Exclude triangles on the bed plane. Sum each remaining downward face's area projected onto the bed, including stacked projections. This differs from support area. Inspect bridges, local overlaps, support access, finish, actual toolpaths and first-layer coverage in Studio.
- **Orientation.** Test ±X, ±Y and ±Z and any supplied extra direction. Reject line or point contact and a uniform-solid centroid on or outside the contact hull from the shortlist. Among remaining poses minimize the absolute tensile component normal to the layers when supplied, then projected area above the warning angle, then total downward projection. Prefer larger contact and then less height to break ties. Green rows are tied candidates. This order ignores build volume, real mass distribution, adhesion, critical faces, tolerances and support cost. A required bed face or interface takes precedence. The underside panel illustrates +Z when it loses, otherwise the most exposed pose.
- **Files.** `screen.json` includes the STL digest, results, placement transforms and evidence hashes. Use rotation times the input point plus translation. `screen.png` shows the minimum known sample per original triangle and marks fully unknown faces separately. Shading provides depth. `samples.npz` stores zero-based face IDs, points, patch weights, distances (NaN for unknown), per-face angles and bed masks. `roots.json` gives edge endpoints and face IDs. `report.md` summarizes the findings.
- **Freshness.** To bind a reviewed screen to its job add a relative `screen_report` path to `review.json`, for example `"screen_report": "screen-abc123/screen.json"`. The existing checker validates the job name, source digest and three supporting artifacts. This leaves reviewer decisions separate. Re-run after changes to the mesh, intended orientation or assumptions.

## Independent mesh checks

Run `./install.sh --engineering` once to add the packages pinned in dtp/requirements-engineering.txt to the preview environment. Then pass `--crosscheck` on the command line or `crosscheck: true` to `dtp_screen`. The basic install stays at NumPy, Shapely and Pillow.

Trimesh checks closure and winding. SciPy counts face-connected shells. Manifold3D accepts or rejects the indexed surface and reports its genus. Both volume integrations must match the built-in signed volume to a relative 1e-8. Any disagreement stops the screen. The input is never repaired, and an explicit request never falls back to the built-in check alone. The report gains a `crosscheck` entry with package versions, volumes, shell count and genus. All other results are unchanged.

## Speed

Sections and the wall scan run as NumPy array operations. The coarse thickness comparison reuses the rays of triangles that neither resolution subdivides. Reports and section areas are identical to the earlier implementation on all four bundled models.

| Model | Triangles | One section before, ms | After, ms | Full screen before, s | After, s | With cross-check, s |
|---|---|---|---|---|---|---|
| detail | 1,370 | 2.8 | 0.9 | 0.035 | 0.039 | 0.041 |
| bracket | 13,840 | 10.5 | 0.7 | 0.59 | 0.39 | 0.40 |
| coupon | 26,566 | 24.4 | 3.2 | 1.17 | 0.75 | 0.78 |
| organizer | 89,698 | 70.0 | 5.1 | 3.75 | 2.48 | 2.57 |

Best of five sections and three screens on an Apple M2 Max with Python 3.15.2, NumPy 2.5.5 and Shapely 2.2.0, measured 2026-12-12. The small detail model shows no gain on the full screen. Expect different absolute times on other machines.

## Acting on findings

Start with the intended bed face down and +Z up. Review each horizontal underside above the bed, even if a different orientation avoids it. The screen sums downward triangles by bed-relative height rounded to 0.0001 mm. A level can include several features. For a possible full ring it estimates radial width from the XY bounds and sampled radii, checking area against a complete annulus within 1%. Inspect the section to distinguish an external flange from an internal shelf. For a free flange, try a taper with rise equal to or greater than the radial run. Verify available space, fit, surface finish and actual overlap. Bridge anchors and sloping faces need separate review.

For revisions with matching build direction and datums, provide the previous job. The earlier filename defaults to the current one. The equivalent tool inputs are `before` and `before_file`.

```sh
local/preview-env/bin/python -m dtp.screen part-r2 --file revised.stl --before part-r1 --before-file original.stl
python3 workflow.py design part-r2
```

The screen saves a private snapshot of the earlier mesh, compares XYZ extents and reports area at each height in both revisions. Check for shifted features and measure protected dimensions separately. A removed horizontal shelf alone cannot establish printability.

1. In `review.json` set `screen_report` to the job-relative path of `screen.json`. Use `screen_reports` for a list of additional paths. Cover every top-level STL. Rerun older screens that lack decisions.
2. Open the adjacent `decisions.json`. Keep each generated action, check and screen digest. For each finding set `decision` to `verified`, `retain` or `inapplicable`, explain the result or exception in `reason` and link a job-relative file in `evidence`. Leave unresolved items pending. For a change use a separate revision, rerun the screen and document the new measurements. A pending finding can proceed to analysis slicing when toolpaths are the missing evidence.
3. Run `workflow.py design` to check these records independently of slicing. The final `workflow.py check` repeats the checks. Both check bookkeeping. Reviewers must assess the evidence and keep unsafe conditions open.

For a mesh the screen cannot process, document the reason and an independent manual geometry review covering the same issues. Only when complete, add an entry under `manual_screens` keyed by STL filename with its `sha256`, `reason`, job-relative `evidence` path and `status` of `reviewed`. An existing screen for the file requires its decisions.

Use the [correction study](improve.md) for reorientation on a new copy or to explore reinforcement in the trusted bracket exercise. The screen also lists local changes to investigate and how to verify them.

## Limits

The preliminary check rejects broken edges, winding or normal conflicts, multiple shells and nonpositive volume. A bounding box hierarchy filters candidate triangles for exact integer and rational contact tests. A duplicate, coplanar overlap, crossing or touch beyond the shared vertex or edge blocks analysis. A scan exceeding 1.5 million candidates or 150 million tree visits stops incomplete. Use the mesh command with `--intersections` for face IDs and coordinates of the first 32 pairs. Non-manifold vertices still need separate review. Use verified exports and keep questionable geometry pending. The limits are 200,000 triangles, 300,000 sampled patches and bounded traversal and image work. If the screen stops, report the gap. A split or simplified mesh needs its own review. The report remains a geometric estimate until checked against CAD, slices and physical trials.
