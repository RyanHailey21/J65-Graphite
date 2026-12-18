# J65 Rev K · Fit prototype

Replace only [P01](P01-pin-housing.stl) and [P04](P04-front-cover.stl) on Rev J.
Do not mix these with earlier shells. From Rev I also add twelve [P12](P12-roller-spacer.stl)
spacers and use one 625ZZ per axle.

![Orange P12 spacers on both sides of each bearing](../docs/Rollers.png)

Replace P01, P04, P07, P08 and P09 from Rev H. [F-01](../tests/data/F-01/STATUS.md)
also needs the updated P03. The table shows the original grouping only. Use the complete matched set. Each part ID stays with its function across
revisions. P05 is retired. The STL files are oriented for printing.

| Build F-01 | Parts | Material |
| --- | --- | --- |
| K1 SE plate 1 | [P01 pin housing](P01-pin-housing.stl), [P10 output link](P10-output-link.stl) | PLA |
| K1 SE plate 2 | [P02 motor cradle](P02-motor-cradle.stl), [P04 front cover](P04-front-cover.stl) | PLA |
| K2 plate 1 | [P06 magnet boss](P06-magnet-boss.stl), [P07 eccentric](P07-eccentric.stl), [P08 cycloidal disc](P08-cycloidal-disc.stl) | PETG |
| K2 plate 2 | [P03 encoder mount](P03-encoder-mount.stl), [P09 output carrier](P09-output-carrier.stl), [P11 axle bridge](P11-axle-bridge.stl) | PETG |

## Work printers

[Rev K replacement plates](https://github.com/RyanHailey21/J65-Graphite/releases/tag/rev-k-prusa-pla)
include a P01-P04 pair and a P04-only option. Run one file for CORE One HF 0.4 mm or
single-tool XL 0.4 mm. PLA, 0.25 mm layers, two walls, 4% gyroid and organic
supports from the bed. Use PLA only for unpowered fit checks.

## PETG study

For a generic PETG fit study use a 0.4 mm nozzle, 0.28 mm layers and a
0.20 mm first layer. Use [two walls and 6% gyroid](fit-core.ini) on P06–P08
and [5% gyroid](fit-shell.ini) elsewhere. For P01, P02, P04, P08, P09, P10 and P11 override the profiles with
two top layers, two bottom layers and 4% gyroid. Use four walls on P03 for the
tapped holes (`--perimeters 4`) and one wall on the remaining shells. Enable organic trees
from the bed on P01, P04 and P09. [Fit estimates](../reports/Fit-slices.csv)
use these settings. The [control slices](../reports/Slice-estimates.csv)
use heavier settings for comparison. Reslice for the actual machine.
[Fit trials](trials/) check local interfaces only.

Print P10 with lettering up. Clear the opposing triangular marks on P04
and P10. A contrasting paint fill makes them easier to align. Keep
coatings off fits and running surfaces.

## Assembly checks with power isolated

![P04 sockets and larger key recess around one screw](../docs/Cover-key.png)

- Confirm the 23 mm PCB has four holes on a centered 17 mm square.
  The provisional model assumes 3.2 mm clearance holes and 5.5 mm screw heads.
  Check copper, component and solder clearance on both faces. Do not enlarge the PCB.
  With the chip facing the magnet, fit four M3 × 6 screws through the PCB into
  the 2.55 mm pilots in P03. Tap the plastic M3 × 0.5 first. No inserts.
  Seat lightly. Expect 0.4 mm rear projection with a 1.6 mm board. Check the
  1.5 mm nominal chip gap by hand. The outer M3 × 16 pair secures P03 to P02.
- Leave the track pins out until the disc is inside P01. Clear support, then
  check each socket with a loose 3 × 25 mm pin. Dry-fit the keyed cover empty.
- Place six 5 × 25 mm axles on P11. On each axle stack P12, one 625ZZ, then P12.
  Each spacer is 5 mm long, 7 mm OD and 5.25 mm ID. Remove brim and check
  that each slips freely onto the axle. Only the inner ring should touch.
  Check for shield rub and free outer-ring rotation with P09 installed.
  Nominal stack endplay is 0.4 mm. Stop if the stack binds or tilts.
  Fit P08 over the stacks with its Ø47 pocket facing P11 and the motor.
  The centered 6005ZZ seats 2 mm below the pocket entrance against the
  shoulder at z = 33.5 mm. Check race retention and all four motor screw passages.
- With the cover off, lower the bridge and disc concentrically through
  P01. Keep the disc above the lower socket ring.
  Fit the crank from the cover side before fitting P09. Move the disc
  laterally to seat the offset journal. Verify access and fit without forcing.
- Align P08 with the track and slide 61 steel pins (3 × 25 mm) axially
  into P01 from the cover side. Seat each in its blind socket. A bottomed pin projects 3.3 mm
  above the split face. Stop if any pin tips inward or sits high.
- Seat P09 without force. Check that all six columns touch. Use six M3 × 20
  screws in opposing pairs after testing the pilots on scrap. Confirm free
  rotation, no shield rubbing, and no rocking or migration of the axles.
- Align the one raised screw boss with the larger recess in P04. Lower
  the cover straight over the pins. If the faces do not meet by hand, lift
  it and check alignment. Never pull it down with screws. Mount P04 with
  six M3 × 22 screws. Check wire
  clearance, full travel by hand, and retention. Stop for binding, cracking,
  loose pins or plate separation. The 5 N·m continuous target remains unverified.

The nominal roller contact width drops from 15 to 5 mm per axle. Under equal
load sharing across the old stack, the new line load triples. Inspect P08
for indentation, cracking and wear before considering powered tests.

At midstroke the short end of P10 points to the fixed P04 triangle.
Look down the shaft and align the triangle tips. Use the
[manual home instructions](../Controller/README.md) after every reset.

Use four 6005ZZ and six 625ZZ bearings. The assembly uses 33 M3
screws. Under-head lengths and quantities are 6 mm × 8, 8 mm × 4,
16 mm × 6, 20 mm × 6, 22 mm × 6 and 40 mm × 3. Verify fits and
thread engagement before use. This mixed-material build is for unpowered checks.
