# Fine-detail gauge

![SolidCraft reference](model.png)

An intentionally difficult set of nine fins for testing preview sensitivity. The base is the XY plane. All dimensions below are design inputs or calculations. No physical print has been performed.

| Feature | mm | CAD tolerance | Source | Confidence |
|---|---|---|---|---|
| Envelope | 18 × 6 × 2 | ±0.001 | specified | high |
| Rail width | 1 | ±0.001 | specified | high |
| Fin pitch | 2 | ±0.001 | specified | high |
| Fin widths from low to high X | 0.20 to 0.60, step 0.05 | ±0.001 | derived | high |

Add 5 × 2 × fin width in cubic mm per join to the 36 cubic mm rail. Compare the section at Z = 1.01 mm with 0.42 and 0.32 mm line widths, then a 0.10 mm outward offset. The darkest fins accommodate the assumed footprint. Check any eventual result in real sliced layers. Do not infer recommended nozzle settings from this exercise.
