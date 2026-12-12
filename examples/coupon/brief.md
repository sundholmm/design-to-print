# Pin and bore gauge

![Bore plate](model.png)
![Separate pin](pin.png)

A full-scale exercise for comparing clearances. Keep both parts upright with Z along the pin and bore axes. The plate and pin are separate exports. Arrange them apart in Studio. Record their orientation and identical process settings before any physical trial.

| Feature | mm | CAD tolerance | Source | Confidence |
|---|---|---|---|---|
| Plate | 52 × 18 × 5 | ±0.001 | specified | high |
| Pin diameter × length | 6 × 16 | ±0.001 | specified | high |
| Bore diameters from low to high X | 6.2, 6.4, 6.6 | ±0.001 | derived from pin plus one to three 0.2 increments | high |
| Radial gaps | 0.1, 0.2, 0.3 | ±0.001 | derived | high for CAD only |

Subtract π × diameter² × 5 / 4 per bore. Check axes at X = 10, 26, 42 and Y = 9. Pin volume is π × 3² × 16. Keep pinDia identical in both scripts. Mark the low-X end when removing the plate. Record measured dimensions and insertion effort per bore. No winning clearance is assumed.
