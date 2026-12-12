# See what changes before printing

The `detail` demo has nine fins from 0.20 to 0.60 mm wide. The comparison below comes from an actual XY section of its exported mesh. Red marks material a circular line footprint cannot cover while staying inside the outline.

![Three geometric comparisons of thin fins at two line widths and a positive outline offset](../examples/detail/comparison.png)

The 0.42 mm footprint flags five fins. At 0.32 mm it flags three. Growing the outline also changes clearances. These are geometric estimates. Inspect actual G-code before deciding what will print. [Reproduce this image](previews.md) or inspect the [measurements](../examples/detail/comparison.json).

## What survived slicing?

![Middle layer from eight Studio slices of the nine-fin gauge, with G-code paths over the STL](../examples/detail/toolpaths.png)

With a P2S profile, a 0.4 mm nozzle and 0.20 mm layers, Classic retained four or six fins as predicted. Arachne retained all nine at three probe positions across all ten layers. At 65% minimum bead width, Studio annotated a 0.303 mm path for the 0.200 mm fin. That extra width could narrow gaps in lettering. These are slicer results. No physical widths were measured.

[Run the experiment or compare saved slices](experiments.md). The report keeps warnings visible, including the T65535 processor error observed in these slices. It never grants print approval.
