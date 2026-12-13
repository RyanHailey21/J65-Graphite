# SolidCraft parts library

Edit geometry, finish and [physical materials](../docs/materials.md) here.
Open ../cad/J65.sc with this folder beside cad/. SolidCraft caches linked
geometry. Rebuild and verify before releasing an edit. Preserve the relative
folder layout when sharing. A part keeps its revision until its design changes.

The [inventory](../reports/Parts.csv) counts purchased units. The motor and
6005 bearing files link pairs from Components/. J65 places the same halves
independently so the rotor and races can turn. Dowels and 625 bearings use
SolidCraft catalog geometry. Hardware is simplified for fit checks.

M3 screws seat at the origin and extend along negative Z. Nominal shanks
are 3 mm. Tapped placements override shankDia to 2.55 mm to represent
engagement without modeled threads. The AS5600 mounting fit is provisional.
See [assembly checks](../Print/README.md#assembly-checks-with-power-isolated).

Run `python tools/parts.py` to check placement, source fingerprints and
inventory. Use `--refresh` to update the CSV after a reviewed rebuild.
Use `--package` to bundle the assembly and its links and test the extracted copy.
