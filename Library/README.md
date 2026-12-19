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

## ARC arm

Open [ARC.sc](../cad/ARC.sc). Edit the 49 custom designs in [Arm/Parts](Arm/Parts).
[Arm/Catalog](Arm/Catalog) holds 45 purchased-part envelopes. These retain imported
solids. Converted sketches preserve geometry, with no guarantee of the original
design constraints. Source densities are estimates, including effective print
densities. They do not establish measured mass or structural properties.

The two editable shoulder frames match the sealed Rev M copies in [ARC](ARC).
Leave the sealed copies intact. Both sides still share its Sleeve.sc. The drives
share [J65.sc](../cad/J65.sc) and the actuator library above.

Edit placements, axes, limits and named poses in [arm.json](../cad/arm.json).
The matrices use row-major 3 × 4 transforms in mm. STOW defines the initial
groups. The other frames are independent checks against the source arm.
[arm.py](../cad/arm.py) assembles the mechanism and studies. Run
`python tools/arc.py --build` and inspect `build/arm/cad/ARC.sc`.
Copy the reviewed assembly to `cad/ARC.sc` and run
`python tools/arc.py --review` on the saved file. Keep the relative library paths.
Any physical changes require a new revision and new evidence.

[Source conversion](../tools/migration/README.md) is for reproducing the original
import only. Normal editing and review use SolidCraft and Python.

### ARC-01 · Arm fit plate

Run `python tools/arm_plate.py` to generate the linked plate and STL under
`build/arc-petg/`. Keep the 22 placements together and disable auto-orientation.
Check the sliced supports and brims against the bed. The geometry check covers
the solids only. PETG substitutes for the steel, aluminum and carbon parts on
this unloaded fit plate. The design materials and Rev M drives are unchanged.

Both shoulder hubs retain 17 mm flats and a 20 mm pilot. Remove brim and
support residue before seating them in P09. Check by hand before fastening.
The revised hubs have beveled entries and sloped flange undersides. The two
19 mm leveling hubs now enter 19.2 mm sockets. The left crank bearing seat
is 18.15 mm. Check for play and retention before using any bearing seat.
The right crank, roll hub and leveling hubs have new lead-ins.

Two wrist cradle bosses cleared the servo after local relief. SolidCraft
checked 49 selected bodies against the assembly at STOW, with zero overlaps
in 471 candidate pairs and none skipped. A separate check of the frames,
sleeves, P04s and P09s against the arm cleared all 14 named poses. Motion
between poses, printed fit and strength remain unverified.
