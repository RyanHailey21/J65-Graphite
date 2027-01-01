# SolidCraft parts library

Edit geometry, finish and [physical materials](../docs/materials.md) here.
Open ../cad/J65.sc with this folder beside cad/. SolidCraft caches linked
geometry. Rebuild and verify before releasing an edit. Preserve the relative
folder layout when sharing. A part keeps its revision until its design changes.

The [inventory](../reports/Parts.csv) counts purchased units. The motor and
6005 bearing files link pairs from Components/. J65 places the same halves
independently so the rotor and races can turn. Dowels and 625 bearings use
SolidCraft catalog geometry. Hardware is simplified for fit checks.

M3 screws seat at the origin and extend along negative Z. Nominal shanks
are 3 mm. Tapped placements override shankDia to 2.55 mm to represent
engagement without modeled threads. The AS5600 mounting fit is provisional.
See [assembly checks](../Print/README.md#assembly-checks-with-power-isolated).

Run `python tools/parts.py` to check placement, source fingerprints and
inventory. Use `--refresh` to update the CSV after a reviewed rebuild.
Use `--package` to bundle the assembly and its links and test the extracted copy.

## ARC arm

Open [ARC.sc](../cad/ARC.sc). Edit the 49 custom designs in [Arm/Parts](Arm/Parts).
[Arm/Catalog](Arm/Catalog) holds 45 purchased-part envelopes. These retain imported
solids. Converted sketches preserve geometry, with no guarantee of the original
design constraints. Source densities are estimates, including effective print
densities. They do not establish measured mass or structural properties.

The two editable shoulder frames match the sealed Rev M copies in [ARC](ARC).
Leave the sealed copies intact. Both sides still share its Sleeve.sc. The drives
share [J65.sc](../cad/J65.sc) and the actuator library above.

Edit placements, axes, limits and named poses in [arm.json](../cad/arm.json).
The matrices use row-major 3 × 4 transforms in mm. STOW defines the initial
groups. The other frames are independent checks against the source arm.
[arm.py](../cad/arm.py) assembles the mechanism and studies. Run
`python tools/arc.py --build` and inspect `build/arm/cad/ARC.sc`.
Copy the reviewed assembly to `cad/ARC.sc` and run
`python tools/arc.py --review` on the saved file. Keep the relative library paths.
Any physical changes require a new revision and new evidence.

The [original ARC importer](https://github.com/RyanHailey21/J65-Graphite/tree/71098317ce6891001064673d99cfb47ac867d4e5/tools/migration)
is archived with its source revision. Edit and review the converted arm in SolidCraft.

### ARC-01 · Arm fit plate

Run `python tools/arm_plate.py` to generate the linked plate and STL under
`build/arc-petg/`. Keep the 22 placements together and disable auto-orientation.
Check the sliced supports and brims against the bed. The geometry check covers
the solids only. PETG substitutes for the steel, aluminum and carbon parts on
this unloaded fit plate. The design materials and Rev M drives are unchanged.

Both shoulder hubs retain 17 mm flats and a 20 mm pilot. Remove brim and
support residue before seating them in P09. Check by hand before fastening.
The revised hubs have beveled entries and sloped flange undersides. The two
19 mm leveling hubs now enter 19.2 mm sockets. The left crank bearing seat
is 18.15 mm. Check for play and retention before using any bearing seat.
The right crank, roll hub and leveling hubs have new lead-ins.

Two wrist cradle bosses cleared the servo after local relief. SolidCraft
checked 49 selected bodies against the assembly at STOW, with zero overlaps
in 471 candidate pairs and none skipped. A separate check of the frames,
sleeves, P04s and P09s against the arm cleared all 14 named poses. Motion
between poses, printed fit and strength remain unverified.

### ARC-07 · Printed arm and wrist

Run `python tools/printed_arm.py` to stage `build/arc-07/review/`. Keep Rev M
in `cad/ARC.sc`. Close the clean preview before rebuilding in place.
Use `--output build/arc-07/next` when comparing two builds in SolidCraft.
For faster read-only interference checks use
`--inspection-cli PATH` with the compatible 0.66.0 CLI. Reopened solid centers
and volumes must match before the sweep. See `pilot.log` and `sweep.log`.

Open the staged `print/ARC-07-Lock.sc` for the exploded joint and
`cad/ARC-07.sc` for the full arm. Keep the staged folders together.
If needed, use `solidcraft-cli mcp --connect 127.0.0.1:PORT --allow-path STAGE`
with the desktop listener and absolute stage path. Verify `document.list`.

Edit the native forearm blank in `Arm/Prototypes/Forearm-ARC-02.sc`,
the other sections in `Arm/Prototypes/links.py` and common retention geometry
in `Arm/Prototypes/splice.py`. The deck derives from the native base.
Only the staged clip's display loop is trimmed flush with its pad.

The build produces `ARC-07-arm.zip` with seven PrusaSlicer projects, STLs
and a JSON report. A full build also runs the [assembly guide](../docs/assembly/README.md)
through uv. Use `--skip-guide` for a geometry and slice iteration.
Open each **3MF as a project** to retain placement and
support settings. STLs carry geometry only. The local G-code is for
comparison on an Ender-3 S1 Pro with a 0.4 mm nozzle and PETG. Review the
actual printer profile and preview before printing. Use PETG for spring tabs.

- `--wrist` rebuilds just the two wrist plates in `build/arc-07/wrist/`
  and packages `ARC-07-wrist-and-gripper.zip`. It skips arm verification.
- `--slice-only` reuses staged meshes with the preview open. Pair it with
  `--wrist` for the wrist folder. Changes to mesh, settings or slicer
  invalidate cached slices.
- `--cad-only` skips slicing. Otherwise install PrusaSlicer with Creality
  presets. Use `--slicer PATH` if the CLI is outside its normal location.

[plates.py](Arm/Prototypes/plates.py) names the revision and plates.
[fit.ini](Arm/Prototypes/fit.ini) sets the light comparison profile.
The native placements fix the bed faces. Recheck orientation and bridges
after geometry changes. Organic trees grow from the bed where needed.

- Clear all flex slots and windows. Match the roof slopes and slide each half
  up to the center stops. Check both catches on each end through the windows.
  Squeeze the two opposite catches inward and withdraw one half to release.
  No adhesive or additional hardware at the seven splices.
- The forearm sleeve seats 32 mm per side. Retain the rear pivot tube and
  shaft interfaces. Omit both old forearm standoffs and their four screws.
- Two wide sleeves and four narrow sleeves seat 20 mm per side. Keep both
  keyed upper ties. The two drive rods and first leveling rod are identical
  340 mm links. Face the raised sections inward on the drives and outboard
  on the first leveling rod. The notched 350 mm link goes to the wrist.

The nominal sleeve clearance is 0.20 mm per face. The check pulls each
rigid half 0.60 mm to verify that its catch obstructs removal. It does
not model insertion, play, fatigue or load capacity. Check tab return
and retention by hand with power disconnected. Unloaded prototype only.

#### Wrist and gripper

The native recipes in [end_effector.py](Arm/Prototypes/end_effector.py)
build 15 definitions for 18 PETG pieces. Select **Gripper forks** in
the staged arm. Keep plate orientation. The wrist shaft, 6704, servo
hardware, return spring and contact skins carry over.

- **Forks-Palm** prints 15 pieces with supports disabled automatically.
  The gear faces, palm back and clip lie flat. The roll stem stands
  upright. Check the bridges across the follower shoe, screw recesses and
  clip slots.
- **Cradle-Jaws** uses automatic trees. Clear the bearing seat and jaw gaps.
- Seat the square stem from the back. Push the two clip fingers through
  the stem from the spring side until both hooks emerge. Check capture,
  backlash and driver access. Install the roll servo from above. Route
  the lead through the rear slot. Seat the 6704 from the front. Verify
  bearing contact on the narrow stem shoulder and check axial float.
  Fit the four M3 studs in the horn and secure the stem through its bore.
  Insert the pitch shaft from the round side toward the flat and fit the clip.
- With the servo fork apart, attach its lower shoe to the horn with both
  countersunk screws. Slide each upper link sideways into its matching
  shoe before fitting the pivot screws. Center the slides and check that
  both pivots enter the shoe. Remove the pivots and slide off the gear
  to reach the horn screws again. Fit the grip servo, seat the spring on
  the follower arbor and mesh the gears at equal jaw extensions. Check
  leg orientation and preload with the actual spring.
- Use twelve M4 x 12 socket heads, eight from above into the forks and four
  from below into the jaw lugs. Use four M4 x 8 button heads at the lower
  palm pivots. Both sizes are already in the arm. Omit the loose linkage
  dowels, thrust washers, clevis screws and inserts, Rev M roll hub and
  palm flange screws. The 3.4 mm pilots need M4 threads. The free bores
  are 4.3 mm. Check free travel and screw retention, especially at the
  lower palm where the head must clear the moving link.

Unloaded hand-motion prototype only. Motion constraints synchronize the
gears. The 14 poses do not prove continuous mesh, tooth strength, servo
fit, jaw force, thread life or safe spring return. Catalog screw shanks
represent thread roots. The spring model omits legs. Check the vendor
servo, spline, cable, mounting screws and access physically.

#### ERB 335 fit plates

`python tools/arm_lab.py` compares each revision’s latest slice SHA-256
with transfers under the same filename. A changed slice is flagged for
review and excluded from automatic preparation. Sent means handed to the
printer. Confirm the physical result separately.

- `--verify` rehearses all seven plates in temporary storage without logging.
- `--prepare next` stages the first unsent group under `build/arc-07/lab/`
  and records fit slices in the print log, published on synchronized main.
  Add `--local` to record the slices without a Git commit or push.
  Select `base`, `forearm` or `wrist` instead of `next` to target one group.
  Steve gets the PETG deck with all seven sleeves, then the two wrist
  jobs in sequence. Kate and Saed get the PLA links, then the forearm
  halves. Do not add the sleeve from the standard forearm plate.
- Use a full reviewed stage, the ERB CLI and the Creality slicer core
  (default `~/mcp/creality-slicer`, override with `--slicer-root`). Use
  an installed stable OrcaSlicer or pass `--orca PATH` for a portable copy.
  The slicer MCP selects matching profiles and preserves packed 3MF layouts.
  The script keeps native orientations and retries a brim
  crossing the purge or edge margin once with a 2 mm outer brim.
- Review the JSON preflight, first layer and isometric image. Confirm the
  material, machine and on-site checks before starting each job separately.
  Use the reviewed digest and log the receipt with `sent --from-ender --fit`.

### Optional spares

Use `python tools/arm_lab.py --prepare spares` for the ARC-07 accessory
plate on Steve. This explicitly repeats the 81-piece PETG plate even after
a transfer. It never joins the normal queue. Use `--verify spares` for a
private rehearsal without logging. Check the sorting SVG, both previews
and preflight. The 3MF contains separate objects in the reviewed positions.
Keep fit substitutes E–L separate from metal and PTFE hardware.

This plate uses 0.25 mm layers after the 0.24 mm first layer for 0.49 and
0.99 mm fit samples. A 2 mm outer brim clears the purge strip. The reviewed
bed faces bridge without trees, which conflicted with the stem clip.
The original slice used 54.90 g in 5 h 20 min. Recheck every regeneration.

## SolidCraft operations

At the first SolidCraft task in a session and after an update, run
`solidcraft-cli --version` and `solidcraft-cli skill`. Read the relevant
bundled guides with `solidcraft-cli skill NAME [FILE]` or MCP
`skill_reference`. Before scripting, read solidcraft-modeling and its
reference.md. Use live `find_commands` with detail or
`solidcraft-cli commands --id ID` for exact parameters. Avoid copying
guides into the repo. Reuse discoveries within the same build.

After an update, reconnect stale MCP sessions, verify `document.list`
against the intended desktop and check the official release notes for
affected features. On Windows use the same installed CLI for both MCP entries.
Run `powershell -File tools/solidcraft_update.ps1 -Register` once to check for
stable releases at sign-in. Running clients defer installation. Windows may
prompt for elevation. See `%LOCALAPPDATA%\SolidCraft\maintenance\last-check.txt`.
Disable it by removing `SolidCraftMaintenance` from Startup Apps.

For plugin work, inspect `plugin.list` and
`plugin.tools` in the live app and compare the relevant Workshop or
upstream release. For approved installs, register the GitHub source for
update checks via URL or, for multi-archive releases, the verified plugin
ZIP and `plugin.install`'s `repository` parameter. Verify `manifest.updates`.
Test changed operations on a copy before a full run.
For interference sweeps, time one representative pose first and check
for skipped or unchecked pairs before committing to the sweep.

Before building custom tools, always check installed capabilities, current
official documentation, the SolidCraft Workshop and maintained upstream
projects. Verify release compatibility and test the relevant operation on
a copy. Reuse a maintained tool where it meets the need. Document any gap
and check with the user before writing a replacement solver or plugin.

For live SolidCraft work, use native MCP in the existing session and check
the active document before editing. CLI rebuilds run in a separate process.
When the first staged CAD preview is usable, open it in the existing live
session and frame the changed area before waiting for release checks.
Confirm the active path with `document.list`. If the configured MCP server
misses the desktop session or cannot open an authorized staged folder,
connect to the enabled local listener with
`solidcraft-cli mcp --connect 127.0.0.1:PORT --allow-path STAGE`.
Open the stage directly. Avoid copying designs into another preview folder.
Activate each superseded clean preview and close it with `document.close`,
the expected ID and `discard=false`. Keep dirty and unrelated tabs. Recheck
the active path with `document.list`. Reuse the current staging folder when
closed. For approved cleanup, retire superseded generated folders after
their tabs are closed. Keep physical build records and release evidence.
Report if the live preview is unavailable.
Save inspection views in a staged copy under `build/`. Saving visibility
changes in `cad/J65.sc` changes the sealed assembly hash.
Use SolidCraft's native MCP or CLI for CAD, assemblies, exploded views, sections,
animations and renders. Use FieldCraft for structural FEA and SolidCraft's
TopOpt plugin for topology studies.
Check geometry and load mapping for every revision. Never reuse a fixed
mesh on a changed design or promote an optimization without validation.
Use Blender or another external renderer only when the user explicitly requests
an external renderer or a higher-end, more computationally expensive render.
A request for better visuals alone stays in SolidCraft. Avoid unnecessary
rendering dependencies and duplicate assets in the repository.
