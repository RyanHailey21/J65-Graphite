# J65 Graphite

[SolidCraft](J65-Graphite.sc) · [STEP](../../cad/J65.step) · [Single-color preview](Single-color.png) · [Exterior mesh checks](../../reports/Finish.txt)

![J65 Graphite studio rendering](Graphite.png)

The orange P10 link carries the J65 engraving and one of two opposing
home marks. The fixed triangle is on the P04 bearing tower. Align them
looking down the shaft before [manual homing](../../Controller/README.md).
The recessed 10° scale is a visual aid. The motor encoder cannot sense
the arm directly.

## Print and finish

Use the [complete print set and assembly notes](../../Print/README.md).
The [axle bridge](../../docs/Cage.png) captures six follower axles.
The [bearing section](../../docs/Bearing-comparison.png) shows the change
to the centered design on the right.

| Mesh | Detail | Optional finish |
| --- | --- | --- |
| P01 | Fluted housing with a beveled base | Dark graphite |
| P02 and P03 | Chamfered motor cradle and rounded rear sensor mount | Dark graphite |
| P04 | Beveled rim, fixed home triangle and 21 engraved ticks | Satin grey |
| P10 | Blended hub, home triangle and recessed J65 signature | Signal orange |

One spool is enough at the analysis settings. Use a single PETG color for the
lowest material cost. For the studio finish use colored stock on hand or
apply a compatible finish to the visible surfaces only. Mask bearing seats,
fastener interfaces, magnets, sensor pads and moving contact surfaces. The
renders show smooth surfaces. STL files carry shape only. Color, paint,
layer texture and support cleanup depend on the actual build.

PrusaSlicer 2.9.7 estimated 862.68 g for the ten production parts and
896.34 g including three trials. P05 is retired. Supports were used on
P01, P04 and P09. Use your calibrated PETG machine profile.

## Verification

[The mesh check](../../reports/Finish.txt) measures the 48 flutes, index spacing and
the two home marks and three recessed glyphs on the exported parts. Flute depth is 0.85 mm and nominal
radial wall to the steel track seats is at least 5.09 mm in the fluted band.
[STEP checks](../../reports/Disc.txt) verify the bearing pocket and four motor screw
passages. The [motion sweep](../../reports/Sweep.csv) covers 41 unloaded poses.
[Slice results](../../reports/Slice-estimates.csv) reuse analysis only for identical meshes.
Check printed clearances, housing stiffness, retention and wire routing physically.
Continuous 5 N·m duty is still unverified. Power remains inhibited.

Run `python variants/rebuild.py graphite --release` from the repository root to regenerate
the assembly and reports. Omit `--release` for native assembly and motion only.
For the render, run Blender from the full build directory with
`blender -b --factory-startup -P PATH_TO_REPO/variants/studio.py`.
Append `-- mono` for the single-color version.
