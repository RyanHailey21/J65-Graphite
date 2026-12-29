# J65 Rev M · ARC fit prototype

Keep P01 and P04 from Rev K. For each shoulder, replace [P09](P09-output-carrier.stl),
omit P10 and its four screws, and use twelve P12 spacers. Keep the ARC
output hubs, their M4 × 8 screws and the inboard linkage bearings.
Remove the original ARC reducers, 6804 bearings and frame mounting inserts.
Retain the deck inserts. Use [A01](ARC/Shoulder-L.stl) for J1 with the
leveling pivot and [A02](ARC/Shoulder-R.stl) for J2. Print one of each.
Print six [A03 sleeves](ARC/Sleeve.stl) per frame, upright on the end face.
These 15 mm sleeves are different from the 5 mm P12 roller spacers.

![Shoulder assembly](../docs/figures/Shoulders.png)

## Work printers

[Rev K replacement plates](https://github.com/RyanHailey21/J65-Graphite/releases/tag/rev-k-prusa-pla)
include a P01-P04 pair and a P04-only option. Run one file for CORE One HF 0.4 mm or
single-tool XL 0.4 mm. PLA, 0.25 mm layers, two walls, 4% gyroid and organic
supports from the bed. Use PLA only for unpowered fit checks.

## PETG study

For a generic PETG fit study use a 0.4 mm nozzle, 0.28 mm layers and a
0.20 mm first layer. Use [two walls and 6% gyroid](fit-core.ini) on P06–P08
and [5% gyroid](fit-shell.ini) elsewhere. For P01, P02, P04, P08, P09 and P11 override the profiles with
two top layers, two bottom layers and 4% gyroid. Use four walls on P03 for the
tapped holes (`--perimeters 4`) and one wall on the remaining shells. Enable organic trees
from the bed on P01, P04 and P09. [Fit estimates](../reports/Fit-slices.csv)
use these settings. The [control slices](../reports/Slice-estimates.csv)
use heavier settings for comparison. Reslice for the actual machine.
[Fit trials](trials/) check local interfaces only.

Frame estimates use two walls, 4% gyroid and bed-only organic supports.
These are fit settings only. Print each frame standing on its foot.
Check the screw seats and bearing register for sag and remove any supports.

## Assembly checks with power isolated

![P04 sockets and larger key recess around one screw](../docs/figures/Cover-key.png)

- Confirm the 23 mm PCB has four holes on a centered 17 mm square.
  This Rev M P03 has a solid back. Keep headers off and check clearance
  for flat chip-side leads. The [Rev O wiring card](../docs/wiring/stage1.pdf)
  applies only to the separate slotted prototype.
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
- With P09 loose, seat the original hub journal in the Ø20.3 pilot and
  engage the hex. Install the ARC M4 × 8 from the gearbox side through
  the Ø9 access bore into the hub. The screw is inaccessible after closing.
  Fit the output bearings before closing P04. Check the hub passes the
  cover opening and the bearing inner races remain free.
- Seat P09 without force. Check that all six columns touch. Use six M3 × 20
  screws in opposing pairs after testing the pilots on scrap. Confirm free
  rotation, no shield rubbing, and no rocking or migration of the axles.
- Align the one raised screw boss with the larger recess in P04. Lower
  the cover straight over the pins. If the faces do not meet by hand, lift
  it and check alignment. Never pull it down with screws.
- Pass six M3 × 40 screws through the frame and slip one A03 sleeve over
  each projecting shank. Align the frame register with the Ø56 tower on
  P04. The tower supports the two output bearings. Keep each sleeve seated
  between its frame boss and P04 while starting the screws into P01.
  Fit the screws before the arm plates restrict tool access. The heads
  sit in the frame. Do not use these long screws without the frame. Check wire
  clearance, full travel by hand, and retention. Stop for binding, cracking,
  loose pins or plate separation. The 5 N·m continuous target remains unverified.

The nominal roller contact width drops from 15 to 5 mm per axle. Under equal
load sharing across the old stack, the new line load triples. Inspect P08
for indentation, cracking and wear before considering powered tests.

The actuator uses four 6005ZZ, six 625ZZ and 29 M3 screws.
Under-head lengths and quantities are 6 mm × 8, 8 mm × 4, 16 mm × 2,
20 mm × 6 and 40 mm × 9. Check all fits and fastener engagement.
See [manual home](../Controller/Commissioning.md#establish-zero-after-every-reset) before commissioning.

## Dispatch and tracking

Use the ERB 335 printer skill for lab jobs and the Creality slicer MCP at
home. Confirm the target, filament, physical checks and both previews.
Start only on request. Verify the live filename after each start.
For ARC, use the [lab planner](../Library/README.md#erb-335-fit-plates).
It runs the slice hook for prepared jobs. Never log them twice.

During rapid prototyping, prioritize short prints and low filament use for
unloaded fit and hand-motion checks, including one-off adapters and spacers.
Accept a possible reprint. Start with two walls, 4% gyroid, two top and two
bottom layers, and 0.28 mm layers where the machine and geometry allow.
Keep printer-specific first-layer settings. Use lighter existing profiles
where suitable. Check the actual paths since thin rings can be all walls.
Add material locally only for a specific fit problem or observed failure.
Compare any heavier choice with the light slice and explain the tradeoff.
Report walls, infill, time and material with the preview. Keep loaded tests
and fixed comparison profiles separate.

For print jobs with registered P or A part IDs, after a successful slice run
`python tools/print_status.py sliced "<output file>"`. After a confirmed
upload run `python tools/print_status.py sent "<output file>" --printer "<name>"`.
Separate part IDs in filenames with hyphens, as in `J65-F-P01-P10.gcode`.
Append `-xN` to a part ID when the plate has multiple copies, as in
`J65-J-P12-x12.gcode`.
Use the same file for both hooks, including when using MCP tools. Skip analysis
slices and failed or uncertain transfers. These hooks and manual refreshes
automatically commit and push only Print/STATUS.md on synchronized main.
For a read-only printer check, query the native status tool directly. Use
`--local` before a subcommand for a private update. If publication fails,
check Git and publish only the pending status change. Never resend a job to
fix a tracking error.
For standalone fit jobs without registered IDs, add `--fit` to both hooks.
This keeps them separate from Rev M production and supports normal refresh.
For lab Enders, inspect `erb335-printers preflight FILE --material PETG`
with the actual material and both previews. After authorization and on-site
checks, pipe the confirmed start receipt directly into the sent hook, e.g.

```powershell
erb335-printers upload steve FILE --print --material PETG --sha256 DIGEST |
    python tools/print_status.py sent FILE --printer Steve --from-ender --fit
```

Use the reviewed digest. Omit `--fit` for numbered production jobs. If
either command fails, check live status and the log before taking action.
Never repeat an upload to repair a missing receipt or failed push.
