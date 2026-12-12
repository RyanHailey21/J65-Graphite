# J65 Graphite · Print the fit trials first

Use the 13 STLs in this folder as a matched set. Print one of each, in millimeters
at 100% scale, flat in the exported orientation. Use a calibrated PETG machine
profile with a 0.4 mm nozzle. Allow about 896 g including trials, plus purge,
supports beyond the estimate and any reprints. Check each sliced preview.

## Fit trials · about 34 g total

1. Start with [Pin-fit](trials/Pin-fit.stl). Hold the clipped corner upper left.
   Top bores measure 3.02, 3.12 and 3.22 mm nominal. Bottom bores measure
   5.00, 5.10 and 5.20 mm. Test the center column against the actual track
   pins and axles. Check axle straightness and the fit through all 625ZZ bearings.
2. Print [Trial-P01](trials/Trial-P01.stl) and [Trial-P08](trials/Trial-P08.stl).
   P01 needs a fixture to locate the 40 mm pins. The thin coupons check profile
   fit only. They cannot verify full-depth bearing seats or pin retention.
3. Resolve tight fits, loose pins or binding before printing the full housing.
   Do not scale the whole assembly to adjust one bore.

## Production · about 863 g

Analysis used six perimeters, 0.16 mm layers and a 0.20 mm first layer.
Use your slicer's PETG temperatures and printer settings.

| Parts | Infill | Support and cleanup |
| --- | --- | --- |
| P01 through P04 | 60% gyroid | Enable supports on P01 and P04. Keep seats clean. |
| P06 through P11 | 100% rectilinear | Support P09 under the raised lands. Print P11 columns up. |

**P05 is retired.** If upgrading from Graphite 7648928, print only P04
and P10. Omit the old sensor arm, its two M3 × 25 screws, the output
AS5600 board and its magnet. Keep P03, P06 and the motor sensor assembly.

Print P10 with lettering up. Clear the opposing triangular marks on P04
and P10. A contrasting paint fill makes them easier to align. Keep
coatings off fits and running surfaces.

## Assembly checks with power isolated

- P01 has 66 open grooves for 3 × 40 mm steel pins. The cover limits axial
  travel. The pins still need inward retention. Use a centering fixture on
  the 58.5 mm pitch radius and qualify a compatible bond before loading.
  Keep adhesive off running faces. No fixture is included.
- Place six 5 × 35 mm axles on P11 with five 625ZZ bearings per axle.
  Fit P08 over the stacks with its Ø47 pocket facing P11 and the motor.
  The centered 6005ZZ seats 7 mm below the pocket entrance against the
  shoulder at z = 38.5 mm. Check race retention and all four motor screw passages.
- Seat P09 without force. Check that all six columns touch. Use six M3 × 20
  screws in opposing pairs after testing the pilots on scrap. Confirm free
  rotation, no shield rubbing, and no rocking or migration of the axles.
- Fit the assembly to P07 and mount P04 with six M3 × 22 screws. Check wire
  clearance, full travel by hand, and retention. Stop for binding, cracking,
  loose pins or plate separation. The 5 N·m continuous target remains unverified.

At midstroke the short end of P10 points to the fixed P04 triangle.
Look down the shaft and align the triangle tips. Use the
[manual home instructions](../Controller/README.md) after every reset.

M3 lengths under the head. The 32 screws include three 16 mm fixture
screws in addition to the 29 in the assembly.

| Length in mm | 6 | 8 | 16 | 20 | 22 | 40 |
| --- | --- | --- | --- | --- | --- | --- |
| Quantity | 4 | 4 | 9 | 6 | 6 | 3 |

[Hardware list](../purchasing/Amazon-US-2026-12-11.csv) · [Slice estimates](../reports/Slice-estimates.csv)
