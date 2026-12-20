# J65 · Rev M · ARC shoulders

Two opposed 60:1 drives replace the printed ARC arm's 30:1 base drives.
Keep the Rev K housing and cover. One 17.2 mm socket in each P09 mates
with either original 17 mm hex hub. J1 drives the upper arm and J2 drives
the crank. Both motors face outboard.

![Rev M SolidCraft assembly at STOW](docs/Assembly.png)

[Actuator](cad/J65.sc) · [STEP](cad/J65.step) · [Parts and assembly](Print/README.md) · [Print log](Print/STATUS.md) · [Revision record](reports/Revision.json)

## Open the integrated arm

Open [cad/ARC.sc](cad/ARC.sc) in SolidCraft with the repository folder layout intact.
It links [J65.sc](cad/J65.sc) twice. Rev M remains the physical baseline.
The full printed arm and four-bar gripper are editable from this checkout.
Use **Twin shoulder drives** or **Gripper** for detail.

- **Donut** and **Pipe** play the task sequences. **Inspection** steps through 14 poses.
- `python tools/arc.py --pose DONUT_PICK` saves a solved inspection copy under
  `build/arm-review/cad/`. Use this for gearbox inspection. Playback alone can leave
  the nested drives at the previous position in SolidCraft 0.67.1.
- `python tools/arc.py --review` checks the saved links, arm poses and drive angles.
  [Editing and rebuild instructions](Library/README.md#arc-arm) cover the library and layout.

![Shoulder interfaces](docs/Shoulders.png)

The assembly spans 353.2 mm including the rear screws, before cables.
Confirm chassis clearance, access, frame stiffness, hex fit and retention
before powered work. The 14 sampled ARC poses and 41 actuator positions
do not establish continuous clearance or a torque rating. Keep power off.
The original ARC controls still assume the previous gearing.

## Design requirements

Preserve engagement, bearing support and mating interfaces. Target 5 N·m
continuous at 5 rpm and test holding separately. Minimize the cost of whole
packs for one joint (target below $60), distinct commercial off-the-shelf
specifications and total material. Prefer existing sizes and account for
supports, spacers and hardware. Keep supplied items, tax and freight separate.

| Per actuator | Rev K | Rev L and M |
| --- | ---: | ---: |
| Distinct modeled hardware specifications | 13 | 12 |
| Hardware pieces | 113 | 109 |
| Printed pieces | 22 | 21 |
| PETG fit estimate | 156.60 g | 149.89 g |

Retiring P10 saves 6.87 g and four screws. P09 adds 0.16 g. Six
M3 × 40 screws replace M3 × 22 using a length already in the joint.
[Whole-pack pricing](reports/Pack-prices.csv) remains unverified.

The actuator is unchanged from Rev L. Separate from the counts above,
each ARC frame now takes six loose sleeves. No new hardware is needed.
At two walls, 4% gyroid and bed-only organic supports, the PETG estimate
for the pair drops from 199.66 g to 189.06 g including all twelve sleeves.
Both drives and mounts total 488.84 g, excluding retained arm components.
The K1 SE PLA left plate with P04 and P09 drops from 153.77 g to 136.15 g.

## Engineering workflow

| Task | Command |
| --- | --- |
| Build, check and slice the [printed arm prototype](Library/README.md#arc-07--printed-arm-and-wrist) | `python tools/printed_arm.py` |
| Rebuild only the two wrist plates | `python tools/printed_arm.py --wrist` |
| Refresh analysis slices from existing plates | `python tools/printed_arm.py --slice-only` |
| Check the [ERB arm print order](Library/README.md#erb-335-fit-plates) and prior transfers | `python tools/arm_lab.py` |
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
