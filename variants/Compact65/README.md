# Compact65 design audit

Experimental branch of the smooth Graphite geometry. Keep the first prototype intact.
[SolidCraft assembly](J65-Compact65.sc) · [Per-part comparison](reports/Comparison.csv) · [Mechanical calculations](reports/Results.txt)

[Design review](views/Compact65-review.pdf) · [Axial section](views/section.png) · [Disc installed](views/inside.png) · [Disc removed](views/rollers.png)

![Assembled Compact65](views/assembled.png)

![Seven groups from motor to arm](views/exploded.png)

The studio images use the assembly's STEP-derived meshes. The seven visual
groups combine the motor and sensor, and the case and eccentric, from the
nine native SolidCraft groups. The same-scale side views and sections come
directly from SolidCraft. Hatching distinguishes solids. See the [P08 stress report](fea/P08-stress.pdf) and [analysis setup](fea/README.md).

## Decision

Keep 65:1 for this experiment. A thinner roller stack saves more plastic than a small
ratio change alone and keeps the motor current estimate unchanged. At 5 Nm and
5 rpm with assumed 65% efficiency the current proxy is 4.46 A. At 60:1 it is
4.83 A and at 50:1 it is 5.80 A. All exceed the 2.6 A sensing screen for
10 milliohm shunts, gain 50 and 1.30 V swing. No control limits changed.

[96 analytical cases](reports/Screen.csv) cover four ratios, three eccentricities
and eight pitch radii. The screen uses the project shoulder radius criterion
above 1.5 mm and an exploratory 5 mm minimum ligament from follower window to
disc root. 63 pass those two filters only. A 60:1, 55 mm pitch radius, 0.60 mm
eccentric candidate has a 1.705 mm analytical shoulder and 214 N eccentric
load proxy. Revisit it if current headroom is verified. Only the selected
65:1 candidate below received a full CAD and slicing pass.

## Measured geometry and estimated material

| Quantity | Smooth Graphite | Compact65 |
| --- | ---: | ---: |
| Housing OD x height | 132 x 52 mm | 124 x 42 mm |
| Printed stack from P03 rear to P10 face | 137.6 mm | 127.6 mm |
| P08 diameter x thickness | 114.8 x 26 mm | 105.6 x 16 mm |
| Track pitch diameter | 117 mm | 108 mm |
| Eccentricity | 0.60 mm | 0.50 mm |
| Printed solid volume | 711.1 cm3 | 532.5 cm3 |
| PETG prototype profile | 501.63 g | 407.88 g |
| Serial slicer time | 43h 20m | 35h 50m |
| PETG release profile | 859.85 g | 654.10 g |

The comparison uses ten parts, no coupons, and the same PrusaSlicer settings
for both designs. The prototype uses 0.28 mm, three walls, six top and bottom
layers and 15% gyroid. It differs from the mixed lab and home run. Release
settings include solid infill on P06 through P11. Neither column includes metal.
P08 saves 39.93 g, P01 saves 34.27 g and P04 saves 10.98 g on the prototype
profile. Those three changes account for 91% of the 93.75 g savings.

[Shell sensitivity](reports/Lean.csv) applies two walls, four top and bottom
layers and 10% gyroid only to P01 and P04. Substituting those two rows gives
355.63 g and 31h 29m. Treat this as an estimate for fit testing only.
The housing and front race support pins, screws and bearings. Test retention
and distortion before considering thinner shells.

## Hardware and mating changes

Use P01, P04, P07, P08 and P11 as a matched experimental set. P02, P03, P06,
P09 and P10 retain their part geometry. Keep the single motor encoder and
manual homing, 5010 motor, four 6005ZZ bearings, six follower stations on
76 mm pitch, double-ended support and M3 hardware. No part purchases assumed.

- Use 66 steel track pins of 3 x 30 mm and six axles of 5 x 25 mm, replacing
  the 40 mm pins and 35 mm axles. Use 18 instead of 30 625ZZ bearings.
- The internal cover fastener circle changes from 125 to 117 mm. External
  base anchors remain on 106 mm pitch but available pilot depth drops from
  10 to 8.5 mm to clear the sockets. Check screw penetration before use.
  The arm plane moves 10 mm toward the motor. This is not a drop-in assembly.
- P08 bearing shoulder thickness falls from 7 to 2 mm. The outer web falls
  from 9.42 to 5.12 mm. Check bearing retention, pin retention, reversal play,
  wear and the effect of print tolerances before powered testing.
- Centered axle bending proxy improves from 83 to 56 MPa. Eccentric force
  proxy rises from 197 to 237 N. Nominal full-width contact stress proxy
  rises from 46 to 65 MPa. These are comparative models only. Continuous
  torque, holding torque, fatigue and thermal performance remain unverified.

## Evidence and regeneration

The [motion sweep](reports/Sweep.csv) covers 41 interference poses with 144
closed bodies. The [STEP check](reports/Curvature.txt) found 1.581 mm minimum
radius and 0.17985 mm sampled gap. The [release paths](reports/Slice-estimates.csv)
resolve 65 disc lobes and 66 pin grooves. All ten [meshes](reports/Print-check.csv)
have zero open or nonmanifold edges. See the [seat checks](reports/Seats.txt)
and [disc measurements](reports/Disc.txt). Physical fit has not been tested.

Run `python variants/Compact65/compare.py --release` from the repo root
with the [release dependencies](../../docs/README.txt) and Git. It applies both
patches to separate source copies under `build/`, runs the release checks and
prints the Compact65 reports directory. Review those results before promotion.
To reuse builds, supply the Smooth and Compact65 Print directories in that
order instead of `--release`. Add `--lean` for the two-shell comparison.

Run `python tools/review.py` to typeset the saved design and stress reports
using pdfLaTeX with geometry, graphicx and booktabs. The reports read the
published CSV and solver summary. Update the dimensions and views when
changing geometry.
