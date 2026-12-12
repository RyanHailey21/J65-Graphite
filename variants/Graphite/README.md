# J65 Graphite

[SolidCraft](J65-Graphite.sc) · [STEP](../../cad/J65.step) · [Single-color preview](Single-color.png) · [Exterior mesh checks](../../reports/Finish.txt)

![J65 Graphite studio rendering](Graphite.png)

The 48 shallow flutes end before the rim. A paired bevel makes the split between
housing and cover visible. The round sensor bridge follows the output hub, leaving
the orange link as the main visual cue for motion. Recessed 10° marks cover
the sampled arc. They are visual references only. Use encoder feedback for
position and keep the existing travel limits.

## Print and finish

Use the [complete print set and assembly notes](../../Print/README.md).
The [axle bridge](../../docs/Cage.png) captures six follower axles.
The [bearing section](../../docs/Bearing-comparison.png) shows the change
to the centered design on the right.

| Mesh | Detail | Optional finish |
| --- | --- | --- |
| P01 | Fluted housing with a beveled base | Dark graphite |
| P02 and P03 | Chamfered motor cradle and rounded rear sensor mount | Dark graphite |
| P04 | Beveled rim, rounded pedestal and 21 engraved marks | Satin grey |
| P05 | Circular cap with a 0.64 mm deep J65 mark | Graphite with ivory paint fill |
| P10 | Blended hub and beveled openings | Signal orange |

One spool is enough at the analysis settings. Use a single PETG color for the
lowest material cost. For the studio finish use colored stock on hand or
apply a compatible finish to the visible surfaces only. Mask bearing seats,
fastener interfaces, magnets, sensor pads and moving contact surfaces. The
renders show smooth surfaces. STL files carry shape only. Color, paint,
layer texture and support cleanup depend on the actual build.

The PrusaSlicer 2.9.7 estimate with the 0.4 mm analysis profile is 880.28 g
for production parts and 913.94 g including fit trials. Use the exported
orientations, 60% gyroid on P01–P05 and solid P06–P11. Review supports on
P01, P04, P05 and P09. The P05 marked face is down. An unsupported slice
flagged long bridges. The supported slice cleared the warning. Check the
first layers of the mark, especially the center of the 6. Clean the recess
before adding optional paint. Use your own printer and PETG profile.

## Verification

[The mesh check](../../reports/Finish.txt) measures the 48 flutes, index spacing and
three recessed glyphs on the exported parts. Flute depth is 0.85 mm and nominal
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
