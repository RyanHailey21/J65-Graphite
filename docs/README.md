# J65 documentation

| Task | Start here |
| --- | --- |
| Build or review the compact standalone drive | [Rev S preview](../README.md#standalone-prototype--rev-s) |
| Print the Rev M parts | [Print instructions](../Print/README.md) · [Build status](../Print/STATUS.md) |
| Assemble the planetary servo arm | [ARC-07 planetary PDF](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-planetary-guide-v1/guide.pdf) · [Guide sources and J1 fit check](assembly/README.md#planetary-servo-arm) |
| Assemble the Rev M cycloidal arm | [ARC-07 illustrated guide](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-guide-v2/guide.pdf) · [Guide sources](assembly/README.md) |
| Wire the ESP32 and AS5600 | [Stage 1 wiring card](wiring/stage1.pdf) · [USB test](../Controller/Commissioning.md) · [Wiring sources](wiring/README.md) |
| Prepare the MKS and 5010 | [42 · Install the ESP32](wiring/mks-install.pdf) · [43 · Wire encoder 0 and M0](wiring/stage2.pdf) · [Wi-Fi diagnostics](../Controller/Commissioning.md#stage-2--mks-dual-foc-v32-plus) |
| Check the current loop with motors unplugged | [Stage 3 · Locked current-loop test](../Controller/Commissioning.md#stage-3--locked-current-loop-test) |
| Prepare the first unloaded motor jog | [Stage 4A · Voltage mode](../Controller/README.md#stage-4a--unloaded-rotation-test) |
| Test unloaded joint positioning | [Stage 5 · Manual home and return](../Controller/README.md#stage-5--joint-positioning) |
| Inspect an interface | [Arm](figures/Assembly.png) · [Shoulders](figures/Shoulders.png) · [Cover key](figures/Cover-key.png) · [Sockets](figures/Sockets.png) · [Rollers](figures/Rollers.png) |
| Revise the design | [Parts library](../Library/README.md) · [Materials](materials.md) · [Revision procedure](#changing-the-design) |
| Maintain the project | [Build storage](#build-storage) · [Cloud reviews](cloud-maintenance.md) · [Report style](j65.sty) |

## Engineering workflow

Run `python check.py -q` before and after edits with Python 3.11+ and Git.
The check regenerates the recipe, compares saved interfaces, verifies mesh
hashes, recorded motion, print events, physical records and firmware defaults.
With PyYAML installed it also checks the guide sequence against the
prototype placement recipe. CI installs the parser and runs the C++ homing
test. Native body selection and rendering still require the guide build.
The check writes `build/rev-<revision>/manifest.json`. GitHub Actions attaches that
record to the run identified by commit SHA. Text hashes use LF newlines.
Keep G-code out of Git. Publish reviewed plates as release assets with hashes.

## Per-joint requirements

Run python check.py to see hardware variety, quantity, PETG and pricing
coverage. Compare the manifest joint section against the prior revision.
Count each hardware specification once, including each fastener length.
Keep the same slice profile for comparisons. Multiply unit estimates by
the assembly quantities. Explain any increase and report plate totals separately.

For each unsupplied hardware type, enter the Parts.csv filename, offer ID,
units of that type per pack, whole-pack USD price, ISO date and source URL
in reports/Pack-prices.csv. Use the same offer ID for all sizes in a kit.
An incomplete list leaves the hardware subtotal unknown. Refresh quotes
before purchasing. Include any required off-model purchases when checking
the $60 goal. Record supplied items, tax and freight separately.

## Changing the design

1. Advance REVISION and write the intended CHANGE in cad/drive.py. Keep
   existing P numbers. Edit geometry and materials in Library/. Advance only
   changed part filenames and update PRINTED. Update cad/materials.py for
   intended material changes. Keep cad/make.py limited to layout and motion.
   Refresh affected linked modules in SolidCraft. Never patch a generated file. Use python tools/rebuild.py
   to stage a numbered preview in build/. Inspect its timeline and motion.
2. Use the full release command in README.md with SolidCraft CLI and
   PrusaSlicer. uv resolves current dependencies in an isolated environment.
   Inspect STEP, SC, the interference sweep, seats, curvature, contact,
   trials and analysis paths before replacing
   the matched cad, Print and reports outputs. Refresh the native image and
   fit estimates separately. Inspect analysis.zip for the analysis paths.
   Never dispatch analysis G-code.
3. Run python tools/parts.py --refresh after promotion, then
   python -m tools.revision --seal after review. The same revision cannot
   be resealed with different geometry. Start a fresh Print/STATUS.md with
   the new revision, design SHA-256, table header and end marker. Reset
   tests/physical.csv to its header. Git retains prior evidence. Run the
   offline checks and python check.py --review before publishing.

## Build storage

Successful rebuilds mark numbered preview and CAD-only stages under build/.
Each mode keeps its two newest completed stages per revision. Older marked
stages are removed only if unchanged. Add .keep inside a stage to pin it.
Locks, edits, links, tracked files and unmarked stages prevent pruning.
Run python tools/build_storage.py for a dry run or add --apply to prune now.
Release stages, ARC jobs, guide outputs, tools and audit records are outside
the preview policy. Each new release verifies its analysis.zip against the
generated slice/*.gcode before removing the loose analysis copies.

## Interference CLI

If an installed release stalls in interference checks, test a representative
pose with a compatible portable build. Check the reopened geometry and require
zero skipped or unchecked pairs. Use python tools/rebuild.py --release
--inspection-cli PATH to run the interference sweep with that build. The
default CLI still generates the CAD files. Revisions K through M used SolidCraft
0.67.1 to build the assembly and a portable 0.66.0 CLI for the read-only sweep.

## Rev M shoulder inspection

Open cad/ARC.sc. The printed arm with four-bar gripper supplies 266 retained
solids. Two 138-solid actuators and two frames with six sleeves each bring
the total to 556. Use Twin shoulder drives for a close-up. Run
python tools/arc.py --review to check the 17 groups and both 60:1 drives at
14 named poses. This review also checks each editable shoulder against
its sealed Rev M copy for one closed body, matching bounds, center of
mass and volume within 0.00001 mm and 0.00001 mm³. These comparisons use the printed ARC model at da6bff2.
The original translation at STOW matched all solid centers and volumes to within
0.00001 mm and 0.00001 mm³ of the Rev M assembly.

At STOW, SolidCraft checked both frames, sleeves, P04s and P09s against the rest
of the translated assembly. The 0.67.1 inspection timed out. The read-only
0.66.0 check matched all 556 solid centers and volumes, and completed all
361 candidate pairs with no overlaps or skipped pairs.
The original Rev M ARC geometry check found no overlap above 0.0001 mm³ between
the new mounts and retained arm at its 14 named poses. This excludes
wiring, tool access and motion between poses. Repeat on any change
to the arm, frames or interfaces. The actuator sweep is separate.

ARC-01 modifies nine arm definitions. The saved arm passed the 14 pose
and drive checks. The 0.66.0 read-only inspection matched all 556 centers
and volumes from 0.67.1 at STOW. Across the 14 poses, the 18 frame, sleeve,
cover and carrier bodies cleared the 266 retained arm bodies in all 469
candidate pairs. None were skipped. See Library/README.md for fit changes.

Against 5de393a on the same 22-part layout, the PETG estimate fell from
171.73 to 170.55 g and from 21 h 13 min to 21 h. Both used PrusaSlicer
for the Ender-3 S1 Pro, 0.4 mm nozzle, 0.20 mm layers, four walls, five
top and bottom layers, 25% gyroid, organic supports and 4 mm brims.
The parts are for unloaded assembly checks. No new hardware is required.

## Recording a build

Use the sliced and sent commands under Dispatch and tracking in Print/README.md for actual jobs. Include each
P number in the filename separated by hyphens. For repeated parts use
a quantity suffix as in J65-J-P12-x12.gcode. Add operator findings to
Print/STATUS.md. Preserve retries. Only mark Finished after confirmation.
Use the revision letter and a sequential build number, such as F-01.
For a complete print record use the applicable full hashes
separated by spaces in the evidence field, one per completed plate.

For a bench observation save raw data in `tests/data/` and run

```sh
python -m tools.revision --record BUILD YYYY-MM-DD TEST RESULT "OBSERVATION" tests/data/FILE
```

RESULT is pass, fail or inconclusive. Use a separate test name for fit,
retention, moving load, hold, temperature or wear. Commit the evidence and
tests/physical.csv together. A print pass alone never qualifies the joint.

## Commissioning

Follow the [controller instructions](../Controller/README.md) to refresh dependencies and build with PlatformIO.
Keep power disabled. Verify current sensing, protection and actual wiring.
Use independent angle measurement. tests/Test-log.csv is a blank template.
Run python tools/test_duty.py FILE.csv for each single-direction hold.
