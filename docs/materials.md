# J65 Rev M material assignments

Use **Physical Material** in SolidCraft to inspect a body. Display colors
are independent. Edit the native [part](../Library/) and update the
[acceptance checks](../cad/materials.py), then follow the [revision procedure](README.md#changing-the-design). The
[body register](../reports/Materials.csv) lists the CAD reference masses.

| Bodies | Model | Bulk density (g/cm³) |
| --- | --- | ---: |
| P01, P02, P04 | PLA, K1 SE | 1.25 |
| P03, P06, P07, P08, P09, P11, P12 | PETG, K2 | 1.27 |
| ARC frames and A03 sleeves | PETG frame | 1.27 |
| Track pins, axles, screws, shafts | Steel | 7.85 |
| 6005 and 625 bearing envelopes, stator | Steel proxy | 7.85 |
| Motor bell | Aluminum proxy | 2.70 |
| Encoder PCB | [FR-4 proxy](https://www.atlasfibre.com/wp-content/uploads/2024/07/fr4-datasheet-2024.pdf) | 1.85 |
| AS5600 package | [Molding compound proxy](https://www.krayden.com/products/linqsol-emc-1533) | 1.90 |
| Motor encoder magnet | [NdFeB proxy](https://en.rmag.cn/technical) | 7.50 |

P12 uses the PETG design target. PLA spacer plates are for unpowered fit checks.
The other prototype material choices follow the four successful [F-01 plates](../tests/data/F-01/STATUS.md).
Densities come from their G-code profiles. Hardware uses SolidCraft bulk
defaults or the cited representative values. Purchased grades are unknown.
The older stainless parts list used different pin lengths.

Use CAD mass only for solid-volume comparisons. Printed voids, actual
bearing internals, windings, electronics and magnet grade are unresolved.
Use weighed components before sizing the drive from mass or inertia.
Strength, stiffness and thermal properties require grade, print direction,
wall structure and test conditions. Existing contact and axle calculations
use assumed elastic properties. They do not qualify a printed joint.

The imported arm is a placement reference. Its colors do not supply measured physical properties.
