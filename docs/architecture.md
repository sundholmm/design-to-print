# Architecture and trust boundaries

![From the brief through SolidCraft, the Python checks, Bambu Studio and your review to the printer, with findings and trials leading back to a new revision. Sheet metal goes from the checks past Bambu Studio to your review and then to an online shop](architecture.svg)

Codex or Claude runs the workflow. It talks to two external MCP servers: SolidCraft for CAD and the Bambu server for slicing, inspection and the printer. All of them are part of a working setup, and the assistant stops at the start of a job when one is missing. The Python code in this repository is an evidence layer without device access. It reads files, checks records and writes reports. It has no print transport.

## Where things live

| Place | Holds |
|---|---|
| Development checkout | Code, tests, AGENTS.md, skills and docs |
| Daily workspace | The installed software under system/, linked entry points and the private jobs/ and local/. No Git metadata |
| jobs/NAME | One revision and one plate: brief, CAD, exports, slice, reports and review.json |
| local/ | Machine profile, calibration and failure history, and the printer connection file |

## Who produces what

| Producer | Output | Consumer and rule |
|---|---|---|
| Brief and references | Measurement pictures with letter tables, answers mapped to a feature table with datum, units, tolerance, source and confidence | The designer keeps measured, derived and estimated values apart |
| Force and orientation record | Loads, tensile axes, pose table and load diagram bound to the record digest | The reviewer selects a pose or marks the design exploratory. No pose is chosen automatically and no risk is averaged |
| SolidCraft | Native copy, measured solids, topology, views, STEP and one STL per body | The mesh verifier compares the export in the same orientation in mm |
| Geometry screen | Wall checks, undersides by height, orientation comparison and proposals | Each finding needs a decision with evidence. The design and final checks verify the screen digest and mesh identity |
| Studio and Bambu MCP | Editable project, separate sliced archive, settings, warnings and plate metadata | Review uses the exact sliced bytes |
| Sheet metal check | Pass, fail or unknown per supplier limit, from the flat pattern, bend table, holes, body measurement and the volume of the exported STEP file | The gate repeats the check from the bound files. Missing data is never a pass |
| Sliced plate | Rotation, overrides, material and process per object | Each object's layer normal must match its selected pose. Unknown transforms stay pending |
| Reviewer | review.json, reports, screenshots and the slice digest | `workflow.py check` tests bookkeeping only. The reviewer owns interpretation |
| Operator | Trial observations | The local database records context and signed deviation. Presets never change automatically |

## The review gate

`workflow.py preflight`, `design` and `check` and the client tool `dtp_review` run one function in `dtp.mechanics`. The record lives in review.json at schema 3. Preflight needs no mesh. Design binds mesh digests, sections and snap travel. Check reads each object's rotation from the sliced archive. Snap section and travel checks are shared with `dtp.fit`. See the [force and orientation review](mechanics.md) and the [engineering lessons](lessons.md).

Failures are stored in the private history by feature type, layer alignment and strain. No lookup reads a job name.

`dtp.lessons` stores every other print result in the same private database, good or bad, with its feature type, sizes, material and process. Preflight shows matching results as notes. They never pass or hold a review. A new job lists prints that still lack a result.

## Two processes, one gate

`job_type` in review.json chooses the process. Without it the job is a 3D print.

| | 3D print | Sheet metal |
|---|---|---|
| Shared | Brief, function and loads, approach critique, dimensions, fit | The same |
| Geometry | Mesh screen and print pose | `dtp.sheet` compares SolidCraft's measurements with a supplier profile |
| Bound file | The slice | The STEP file |
| Ends with | Approval to print | Approval to order. The shop reviews the file and sets the price |

Supplier limits live in `dtp/suppliers/`, one data file per supplier, each limit with its source, date and status. The code holds rules by feature and no supplier numbers. See [sheet metal parts](sheet-metal.md).

## Boundaries

- `dtp.integrations` locates the CAD CLI, the Studio executable, the preset catalogue and the preview interpreter. A path on disk says nothing about an active MCP connection.
- `dtp.studio` is the only way Studio is started. On macOS it refuses to launch under the Codex sandbox before a process is created. Reading existing archives needs no Studio.
- Only the separate Bambu server talks to the printer. The launcher in `client_bridge.py` reads the private LAN settings when it starts that server, checks file permissions, compares the saved model with the active profile and passes the settings through the child process environment.
- Job lookup reads the daily root and the current root. It never redirects writes.
- The experimental Orca reader, `dtp.orca`, reads saved archives and returns pending evidence.
- The drying planner reads a four-slot snapshot and reports blockers. It never starts hardware.
- The sheet metal checker reads local files. It never uploads, requests a quote or orders.
- The path viewer writes a local HTML projection of commanded lines.

## Client adapters

Codex and Claude Code run the Python utilities directly. Claude Code imports AGENTS.md through CLAUDE.md.

`client_bridge.py` is a stdio MCP server that gives every client the same checks as tools. It offers the review gate, the force and orientation tools, the sheet metal check, the guide, a redacted doctor, [geometry checks](screen.md), [orientation studies](improve.md), section comparison and [Studio experiments](experiments.md). It cannot dispatch a print. The setup wizard adds only missing client entries and leaves existing server definitions unchanged.

## Shared plates and experiments

`dtp.mixed` selects a common process and promotes compatible differences to per-object settings. It validates each object in the editable and sliced archives and groups paths by object before measuring layer increments. plate.json binds the slice digest, placement, meshes and project.

For an [experiment](experiments.md), a summary job references separate plate jobs. `dtp.studio` checks template geometry, presets, embedded G-code and inspection digests. `dtp.toolpaths` parses the extrusion moves. `dtp.experiment` compares layer sections with actual path crossings. A summary is never a printable plate.

## Invalidation

| Change | Redo |
|---|---|
| Datum, model or export | Measurement, slice and review |
| Profile or orientation | Slice and layer inspection |
| Load, pose or feature | Pose table |
| Mesh, pose, material, process or slice | Physical evidence that depended on it |
| Sheet metal model, material or supplier | Measurements, sheet check, accepted findings and STEP file |
| Plate or revision | Start a new job |

Earlier reports are kept. Evidence is local and editable. It is not a signature.
