# J65 · Rev I

Single-stage 60:1 cycloidal robot joint. Rev I links all parts from the
[SolidCraft library](Library/README.md). Keep cad/ and Library/ together.
The 0.60 mm eccentric gives 1.20 mm of travel. Use P01, P04, P07, P08
and P09 as a matched set with 61 new 3 × 25 mm track pins. Use the Rev I
firmware ratio. Earlier 3 × 30 mm pins prevent cover seating.

[Prusa PLA downloads](https://github.com/RyanHailey21/J65-Graphite/releases/tag/rev-i-prusa-pla) · [SolidCraft](cad/J65.sc) · [STEP](cad/J65.step) · [Parts and assembly](Print/README.md) · [Print log](Print/STATUS.md) · [Physical results](tests/physical.csv) · [Revision record](reports/Revision.json)

![J65 Rev I assembly](docs/Assembly.png)

**[Build F-01](tests/data/F-01/physical.csv)** completed four plates and ten parts. The housing, motor cradle,
cover and link are PLA. The other parts are PETG. Fit, retention, wear,
temperature and 5 N·m continuous operation remain unverified. Keep power off.
Rev I has no new physical tests. The motor is a 5010 360 KV with one AS5600 and manual homing.

## Engineering workflow

| Task | Command |
| --- | --- |
| Verify the [parts library](Library/README.md) and [inventory](reports/Parts.csv) | `python tools/parts.py` |
| Verify recorded evidence and generate the revision manifest | `python check.py -q` |
| Replay 41 saved poses without collisions | `python check.py --review` |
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
