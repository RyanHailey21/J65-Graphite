# J65 Rev H · Fit prototype

Only P03 changes from [F-01](../tests/data/F-01/STATUS.md). The table shows the original plate grouping. Use the complete matched set. Each part ID stays with its function across
revisions. P05 is retired. The STL files are oriented for printing.

| Build F-01 | Parts | Material |
| --- | --- | --- |
| K1 SE plate 1 | [P01 pin housing](P01-pin-housing.stl), [P10 output link](P10-output-link.stl) | PLA |
| K1 SE plate 2 | [P02 motor cradle](P02-motor-cradle.stl), [P04 front cover](P04-front-cover.stl) | PLA |
| K2 plate 1 | [P06 magnet boss](P06-magnet-boss.stl), [P07 eccentric](P07-eccentric.stl), [P08 cycloidal disc](P08-cycloidal-disc.stl) | PETG |
| K2 plate 2 | [P03 encoder mount](P03-encoder-mount.stl), [P09 output carrier](P09-output-carrier.stl), [P11 axle bridge](P11-axle-bridge.stl) | PETG |

For a generic PETG fit study use a 0.4 mm nozzle, 0.28 mm layers and a
0.20 mm first layer. Use [two walls and 6% gyroid](fit-core.ini) on P06–P08
and [5% gyroid](fit-shell.ini) elsewhere. Use four walls on P03 for the
tapped holes (`--perimeters 4`) and one wall on the remaining shells. Enable organic trees
from the bed on P01, P04 and P09. [Fit estimates](../reports/Fit-slices.csv)
use these settings. The [control slices](../reports/Slice-estimates.csv)
use heavier settings for comparison. Reslice for the actual machine.
[Fit trials](trials/) check local interfaces only.

Print P10 with lettering up. Clear the opposing triangular marks on P04
and P10. A contrasting paint fill makes them easier to align. Keep
coatings off fits and running surfaces.

## Assembly checks with power isolated

- Confirm the 23 mm PCB has four holes on a centered 17 mm square.
  The provisional model assumes 3.2 mm clearance holes and 5.5 mm screw heads.
  Check copper, component and solder clearance on both faces. Do not enlarge the PCB.
  With the chip facing the magnet, fit four M3 × 6 screws through the PCB into
  the 2.55 mm pilots in P03. Tap the plastic M3 × 0.5 first. No inserts.
  Seat lightly. Expect 0.4 mm rear projection with a 1.6 mm board. Check the
  1.5 mm nominal chip gap by hand. The outer M3 × 16 pair secures P03 to P02.
- P01 has 66 open grooves for 3 × 30 mm steel pins. The cover limits axial
  travel. The pins still need inward retention. Use a centering fixture on
  the 54 mm pitch radius and qualify a compatible bond before loading.
  Keep adhesive off running faces. No fixture is included.
- Place six 5 × 25 mm axles on P11 with three 625ZZ bearings per axle.
  Fit P08 over the stacks with its Ø47 pocket facing P11 and the motor.
  The centered 6005ZZ seats 2 mm below the pocket entrance against the
  shoulder at z = 33.5 mm. Check race retention and all four motor screw passages.
- Seat P09 without force. Check that all six columns touch. Use six M3 × 20
  screws in opposing pairs after testing the pilots on scrap. Confirm free
  rotation, no shield rubbing, and no rocking or migration of the axles.
- Fit the assembly to P07 and mount P04 with six M3 × 22 screws. Check wire
  clearance, full travel by hand, and retention. Stop for binding, cracking,
  loose pins or plate separation. The 5 N·m continuous target remains unverified.

At midstroke the short end of P10 points to the fixed P04 triangle.
Look down the shaft and align the triangle tips. Use the
[manual home instructions](../Controller/README.md) after every reset.

Use four 6005ZZ and eighteen 625ZZ bearings. The assembly uses 33 M3
screws. Under-head lengths and quantities are 6 mm × 8, 8 mm × 4,
16 mm × 6, 20 mm × 6, 22 mm × 6 and 40 mm × 3. Verify fits and
thread engagement before use. This mixed-material build is for unpowered checks.
