# J65 · Rev K

Replace **P01 and P04 together** on Rev J. The 61 steel dowels now seat in
blind sockets at both ends. One screw boss keys the cover. Keep the 60:1 disc,
six centered 625ZZ rollers, twelve spacers, four 6005ZZ bearings and firmware.
See [assembly checks](Print/README.md).

![Rev K lower sockets with one dowel seated](docs/Sockets.png)

[Rev K Prusa replacement plates](https://github.com/RyanHailey21/J65-Graphite/releases/tag/rev-k-prusa-pla) · [SolidCraft](cad/J65.sc) · [STEP](cad/J65.step) · [Parts and assembly](Print/README.md) · [Print log](Print/STATUS.md) · [Physical results](tests/physical.csv) · [Revision record](reports/Revision.json)

**[Build F-01](tests/data/F-01/physical.csv)** completed four plates and ten parts. The housing, motor cradle,
cover and link are PLA. The other parts are PETG. Fit, retention, wear,
temperature and 5 N·m continuous operation remain unverified. Keep power off.
Rev K has no physical tests. The motor is a 5010 360 KV with one AS5600 and manual homing.

## Design requirements

Preserve engagement, bearing support and mating interfaces. Target 5 N·m
continuous at 5 rpm and test holding separately. Minimize the cost of whole
packs for one joint (target below $60), distinct commercial off-the-shelf
specifications and total material. Prefer existing sizes and account for
supports, spacers and hardware. Keep supplied items, tax and freight separate.

| Per joint | Rev J | Rev K |
| --- | ---: | ---: |
| Distinct modeled hardware specifications | 13 | 13 |
| Hardware pieces | 113 | 113 |
| Printed pieces | 22 | 22 |
| PETG fit estimate | 166.18 g | 156.60 g |

Moving the split below the pin tips removes the upper housing overhang.
P01 saves 11.92 g including supports and P04 adds 2.34 g for the sockets. Six M3 lengths still account
for six hardware specifications. The supplied motor and encoder count toward
variety. The [whole-pack budget](reports/Pack-prices.csv) remains unverified.
The PETG study uses per-part estimates. Actual PLA plate totals are separate.

## Engineering workflow

| Task | Command |
| --- | --- |
| Verify the [parts library](Library/README.md) and [inventory](reports/Parts.csv) | `python tools/parts.py` |
| Verify recorded evidence and generate the revision manifest | `python check.py -q` |
| Replay 41 saved poses (motion only) | `python check.py --review` |
| Stage a new SolidCraft assembly and replay motion | `python tools/rebuild.py` |
| Stage a full release with interference checks and analysis slices | `python tools/rebuild.py --release` |
| Package the checked print set | `python tools/package_print.py` |

[drive.py](cad/drive.py) owns the revision, shared dimensions and part names.
[make.py](cad/make.py) places linked parts and defines motion. In SolidCraft select **Joint**
for motion or **Axial stack** for the exploded view. See the
[revision procedure](docs/README.txt) before promoting changes.

GitHub Actions runs offline checks on pushes and pull requests and attaches
a manifest to each successful run. Git history preserves superseded geometry.
[Rev E and the previous experiments](https://github.com/RyanHailey21/J65-Graphite/tree/dab4d5f)
use different hardware. Their FEA, prices and print instructions do not apply.

## Codex workflow review

[AGENTS.md](AGENTS.md) directs Codex to call
[sol_reviewer](.codex/agents/sol_reviewer.toml) before baseline or release
commits and major revision handoffs. The parent reviews Sol's workflow edits
and reruns affected checks. Routine print updates and Git commands outside
Codex do not trigger Sol. For an extra review, ask Codex to “Run the Sol
reviewer.”

## Controller selection

Run `python headroom.py` for the sensitivity comparison over the moving efficiency table.
For measured data, pass both `--v-per-a` and `--swing` followed by their positive values.
Use the largest absolute measured slope and the smallest available linear voltage swing
across both channels and polarities, allowing for measurement uncertainty and offset.
The calculation caps swing at 1.30 V and current at the firmware design guard of 4.9 A.
The actual commissioning limit remains 0.5 A with power disabled.

At 65% assumed efficiency, the moving estimate is 4.833 A. The largest modeled sensitivity
at that current is 0.269 V/A before transient margin. With a 10 mΩ shunt the
[TI device table, page 3](https://www.ti.com/lit/ds/symlink/ina181.pdf) gives these options.

| Amplifier | Gain | Sensitivity | Swing needed | Sensing ceiling |
| --- | ---: | ---: | ---: | ---: |
| INA181A2 | 50 | 0.50 V/A | 2.417 V | 2.60 A |
| INA181A1 | 20 | 0.20 V/A | 0.967 V | 6.50 A |

Prefer a verified A1 assembly at the same price if available. The schematic and example
disagree. Neither establishes what is fitted. Reject the 0.50 V/A option for this target.
Do not substitute a lower software gain for physical verification. A 0.20 V/A board
leaves just 0.067 A below the 4.9 A guard at 65% efficiency and exceeds it at 60%. The current proxy assumes compatible
phase-current and torque conventions. Check actual torque per amp, peak excursions and
thermal limits separately. Record board revision, shunt, amplifier, measured channel
slopes, offsets, polarity, phase mapping and protection checks with each test.
Use independent instrumentation for hold and stroke qualification.
