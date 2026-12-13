# Compare detail before changing the model

Use an unmodified binary STL in the job, exported in mm with the intended layer plane parallel to XY. Verify it first. Install the optional preview environment once with `./install.sh --previews`. This downloads the packages pinned in requirements-preview.txt. It uses Python 3.12 or newer with uv or venv and pip. Run it inside your daily workspace. Older preview environments are left untouched.

## Generate a detail comparison

```sh
python3 -m dtp demo detail
local/preview-env/bin/python -m dtp.preview jobs/demo-detail-001/model.stl \
  --z 1.01 --variant 0 0.42 --variant 0 0.32 --variant 0.10 0.42
```

Substitute the new job name on repeat runs. The command prints a fresh directory holding comparison.png and comparison.json. The JSON includes the mesh SHA-256, inputs, section area, components, holes and estimated uncovered area. Claude Desktop can call dtp_compare with the job name, file model.stl, z 1.01 and variants [[0,0.42],[0,0.32],[0.10,0.42]]. Approve access only to a job you intend to share with that client.

Choose a Z inside the feature, away from mesh vertices. For raised lettering choose a height above the supporting face. Optional `--window XMIN YMIN XMAX YMAX` selects whole section components inside a rectangle. It omits intersecting and outside components. Verify the selected shape against CAD. The window option is CLI only.

## Read the comparison

Each variant is a signed outline offset followed by an assumed extrusion line width, both in mm. Zero offset keeps the outline. A positive offset grows material on every boundary and shrinks holes. An inward offset may separate features. Actual nozzle diameter and selectable line width are different quantities. Check your slicer's limits. The preview changes no model or preset.

The tool intersects triangles with a horizontal plane, assembles closed contours and offsets the resulting polygons. It rolls a disc of half the line width inside the offset region by eroding then expanding the shape. Red indicates area that disc cannot cover without crossing the boundary. All panels use one scale. A smaller red percentage may accompany merged strokes and tiny enclosed pockets. Inspect both the shape and the numbers.

The quality section in comparison.json compares every variant with the original section, even when no zero-offset row was requested. A changed component or hole count calls for visual review. Equal counts cannot establish that the same features survived.

Exact-width features may be flagged when a centreline collapses to zero area. Mesh tessellation and polygon rounding affect small gaps. The estimate omits variable-width paths, material flow, cooling, layer adhesion, supports, paint, machine compensation and actual G-code. Always compare inspected slices for a production decision.
