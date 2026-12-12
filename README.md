# J65 · PETG robot actuator

Open [J65.sc](J65.sc) in SolidCraft and select the **Joint** motion study.
This Rev E prototype is unqualified. Motor power is inhibited.

![SolidCraft assembly showing part colors](docs/preview.png)

## Iterate from this folder

| Command | Result |
| --- | --- |
| `python cad/iterate.py paint` | Apply [palette.py](cad/palette.py) to the saved assembly. Check that only appearances changed. |
| `python cad/iterate.py rebuild` | Regenerate from [make.py](cad/make.py), including appearances. |
| `python check.py` | Compare the saved assembly colors, generator, recorded motion, print reports and firmware defaults. |
| `python check.py --live` | Also replay 41 poses of the saved assembly with SolidCraft CLI. |
| `python headroom.py` | Compare controller sensing options offline. |

The first two commands write a native model, STEP, recipe, measurements and preview under
`build/paint/` or `build/rebuild/`. Each run replaces that mode’s prior preview.
Save edits in SolidCraft before iterating. Review the staged model before promotion.
For paint changes, close the affected files and copy the staged J65.sc, cad/J65.json,
cad/J65.step, cad/J65.csv, reports/measure.json and docs/preview.png to their matching
paths here. Run the live check. Geometry changes also require the full verification
sequence in [the rebuild notes](docs/README.txt) in a working copy.

The live check samples −100° through +100° in 5° steps, 53 bodies per pose,
65:1 counterrotation and 0.60 mm orbit. The unloaded sweep does not extend permitted travel.
Print and slice checks use recorded reports.

## Part colors

| Stationary parts | Drive and output |
| --- | --- |
| P01 · midnight blue track | P06 · violet magnet boss |
| P02 · slate motor cradle | P07 · vermilion eccentric |
| P03 · sea green rear sensor mount | P08 · amber cycloid |
| P04 · ocean blue front race | P09 · cobalt output |
| P05 · turquoise sensor arm | P10 · orange robot link |

Hardware shares finishes by family. Colors identify parts only. Existing print meshes,
[guide](docs/J65-guide.pdf) and [exploded render](docs/J65-exploded.png) retain their original presentation.

## Project map

| Folder | Contents |
| --- | --- |
| [cad](cad/) | Generator, palette, SolidCraft recipe, parameters and STEP |
| [Print](Print/) | Ten part meshes, trial coupons under trials/ and analysis profile |
| [Controller](Controller/) | PlatformIO firmware and vendored SimpleFOC |
| [tests](tests/) | Joint study script and blank hold log |
| [reports](reports/) | Measurements, motion, loads, print checks and historical logs |
| [tools](tools/) | Validation, printing, rendering, documentation and BOM scripts |
| [purchasing](purchasing/) | Historical parts list and workbook |
| [docs](docs/) | Guide, rebuild notes and images |

Use Python 3.10+ for checks. Geometry tools use [requirements.txt](requirements.txt)
with Python 3.12. Run scripts from this directory. Keep generic analysis G-code off printers.

## Open engineering decisions

Confirm the motor interfaces and actual controller sensing range before buying.
The previous five-pack subtotal of $59.36 assumes supplied motor and consumables, excluding tax and shipping.
Delivery to the destination and availability need rechecking. The 10 mΩ, gain 50 version fails the current screen.
At 65% assumed efficiency the target needs about 4.46 A. Confirm torque constant, continuous current,
cooling, wear and output play experimentally. Record real measurements separately from estimates.


## Controller selection

Run `python headroom.py` for the sensitivity comparison over the moving efficiency table.
For measured data, pass both `--v-per-a` and `--swing` followed by their positive values.
Use the largest absolute measured slope and the smallest available linear voltage swing
across both channels and polarities, allowing for measurement uncertainty and offset.
The calculation caps swing at 1.30 V and current at the firmware design guard of 4.9 A.
The actual commissioning limit remains 0.5 A with power disabled.

At 65% assumed efficiency, the moving estimate is 4.461 A. The largest modeled sensitivity
at that current is 0.291 V/A before transient margin. With a 10 mΩ shunt the
[TI device table, page 3](https://www.ti.com/lit/ds/symlink/ina181.pdf) gives these options.

| Amplifier | Gain | Sensitivity | Swing needed | Sensing ceiling |
| --- | ---: | ---: | ---: | ---: |
| INA181A2 | 50 | 0.50 V/A | 2.231 V | 2.60 A |
| INA181A1 | 20 | 0.20 V/A | 0.892 V | 6.50 A |

Prefer a verified A1 assembly at the same price if available. The schematic and example
disagree. Neither establishes what is fitted. Reject the 0.50 V/A option for this target.
Do not substitute a lower software gain for physical verification. A 0.20 V/A board
would still exceed the 4.9 A guard at 55% efficiency. The current proxy assumes compatible
phase-current and torque conventions. Check actual torque per amp, peak excursions and
thermal limits separately. Record board revision, shunt, amplifier, measured channel
slopes, offsets, polarity, phase mapping and protection checks with each test.
Follow guide pages 3–4 for independent hold and stroke qualification.
