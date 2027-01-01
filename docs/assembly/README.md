# Illustrated assembly guides

## Planetary servo arm

Download the [planetary guide, stock lists and J1 retainer](https://github.com/RyanHailey21/J65-Graphite/releases/tag/arc-07-planetary-guide-v1).
Extract the offline ZIP and open `guide.html` for zoom and local check marks.

Run `uv run --upgrade tools/build_guide.py --planetary` on the verified
planetary stage. Open `build/guide-planetary/guide.pdf` or `guide.html`.
The ZIP includes both plus inventories and the CAD record. Use `--model`
to select a saved planetary assembly with its linked files. To stage a new
assembly, see [the planetary builder](../../tools/planetary_arm.py).

| Steps | Work |
| --- | --- |
| 1–5 | Build each reducer. Seat the disc before feeding 52 balls around the rim. |
| 6–9 | Start here with two complete reducers. Fit the deck inserts, sockets, 6804 bearings and slotted saddles. |
| 10–16 | Assemble the rails, cross members, cranks and journals. Check retention before closing the towers. |
| 17–24 | Fit the drive links, forearm and leveling rods. The lift tower includes the G1 standoff. |
| 25–35 | Assemble the pitch and roll joints, palm and jaws. |

**Step 14 · two different M4 washers.** Make one custom steel retainer
for J1, Ø4.2 ID × 13.2 OD × 0.8. Its radial overlap with the modeled 6701ZZ
inner ring is 0.60 mm. The CAD clearances are 0.42 mm to the outer race
and 0.90 mm to the crank. Check actual bearing contact, shield clearance,
axial retention and free rotation by hand. Use the Ø12 washer only at J2.
Both positions use M4 × 8 socket caps.

Use *Arm only* in `hardware.csv` if the two reducers are already built.
Custom parts including the J1 washer appear in `inventory.csv`.
*Quantity* includes both groups. The [planetary recipe](planetary.yaml)
shares linkage steps with [the original recipe](arm.yaml) and resolves
hardware through [the CAD catalog](../../tools/arm_hardware.py).

## Rev M cycloidal arm

The [v2 release](https://github.com/RyanHailey21/J65-Graphite/releases/tag/arc-07-guide-v2)
covers mechanical steps 1–41. Build locally for the complete 43-step guide.
Open `guide.html` for keyboard navigation, zoom and local check marks.
Share `build/guide/guide.zip`. It contains the reader, PDF, step inventory,
hardware totals and `guide.json` with CAD label points, versions and model hash.
Keep the render cache private.

## Parts and hardware

Each step identifies printed parts, off-the-shelf hardware, prebuilt kits,
custom-fabricated parts and PETG fit prints. The latter substitute for metal
or carbon parts on the [ARC-01 plate](../../tools/arm_plate.py) for unloaded
checks only. The hardware appendix and `hardware.csv` include both drives.
Check supplied motors, sensors, magnets and servo horns before ordering.

Steps 1–15 build the Rev M drives. Use the quantities marked **per drive**
once for each shoulder. Step 13 shows both hubs together. Fit their M4
retainers before closing the carriers. Reserve six M3 × 40 screws per
drive for the frames in step 16. **Built** rows in the PDF and offline reader
reuse earlier parts. The inventory CSV omits those rows and its `Quantity`
column already includes both builds.

Steps [42](../wiring/mks-install.pdf) and [43](../wiring/stage2.pdf) cover
one ESP32 and MKS Dual FOC V3.2 PLUS on the bench. Check the unpowered board
before seating the ESP32. Verify the USB power path before plugging it in.
Use USB alone for flashing and 12 V alone for the [Wi-Fi check](../../Controller/Commissioning.md#stage-2--mks-dual-foc-v32-plus).
Keep motors unplugged during diagnostics. Use one existing encoder and motor. The bench
stock is counted once and has blank CAD fields in the inventory.

ARC-07 uses the saved [arm definitions](../../cad/arm.json), prototype
placements and original ARC hardware records. Dimensions are design targets.
The model uses 19 mm tie mounts, 6704ZZ roll support and PA2 × 12 servo
case screws. Confirm the servo variant and fasteners against your hardware.
The deck and pitch mount share ten M3 heat-set inserts. The straight Ø4 mm pockets
are 4.5 mm deep. [McMaster's 94180A331](https://www.mcmaster.com/products/threaded-inserts/specifications-met~astm-standard/)
specifies an 8° taper and a maximum hole diameter of 0.199 in. Verify a
compatible insert before purchase or installation.

## Build

Use SolidCraft CLI (tested with 0.75.0), Python 3.11+ and uv. The guide refreshes
its dependencies, including Typst, at launch. Use uv’s offline mode to reuse
a local cache when disconnected.

- `python tools/printed_arm.py` generates the guide after the full ARC checks
  and analysis slices. A custom stage writes its own `guide/` folder.
  Wrist-only, CAD-only, slice-only and `--skip-guide` builds skip this step.
- `uv run --upgrade tools/build_guide.py` uses the saved ARC prototype without rebuilding
  or reslicing. From a clean checkout stage it via `python tools/printed_arm.py --cad-only`.
- `uv run --upgrade tools/build_guide.py --watch` listens for local saves until Ctrl+C.
  Refresh the reader after a successful build. Refresh stale links in CAD and
  save the assembly first. Reading source code edits requires restaging CAD.
  Avoid running a watcher and a full build into the same output at once.

## Reuse

Copy `arm.yaml`, replace its metadata, catalog and steps, then run
`uv run --upgrade tools/build_guide.py --model path/to/model.sc --recipe path/to/steps.yaml --out build/example`.
Use a separate output per design. Use `--jobs 1` on a low-memory host.
The saved assembly needs named components. Inspect `cache/assembly.json` locally
for the component tree, link paths and BOM. This cache can contain absolute paths.

- Add one `catalog` row per CAD definition with its name, source, short
  specification and optional off-the-shelf purchasing note. Use exact names
  or full assembly paths for ambiguous names. Sources are `Printed`, `Fit print`,
  `Off-the-shelf`, `Custom` and `Kit`. Identical hardware specifications and notes
  merge across steps. Reuse YAML anchors for interchangeable items. Review
  this mapping when dimensions change under an existing name.
- `modules` names prebuilt assemblies. ARC's `drive` block expands J1 and J2
  with [drive.yaml](drive.yaml) using the linked J65 model. The builder pairs
  motor components and bearing races by origin and checks each drive against
  [Parts.csv](../../reports/Parts.csv). Keep the order aligned with the
  [Rev M checks](../../Print/README.md#assembly-checks-with-power-isolated).
  `handoff` inserts the arm hub step immediately before `resume`.
  Split printed links count as kits of two halves and a sleeve.
- Each step has a unique `id`, `section`, short `title`, `do`, `check` and
  one to seven `add` or `move` rows. Keep sections contiguous. Each `add` contains a
  component definition path, expected quantity, display name and optional
  exploded displacement in world millimeters. Quote wildcards. Use one
  definition per row for an accurate thumbnail. Counts come from placements.
  To select a particular instance, append its occurrence name (`End/Bolt@Bolt:2`).
  SolidCraft colors by body name. Keep other copies of the highlighted
  definition out of the same step's installed context. A `move` references
  a completed step, label, description and displacement without adding stock.
  `spread` adds axial separation proportional to the original Z spacing.
- `show` references earlier step IDs or individual rows such as `deck.A`.
  `view` accepts a saved view or native camera object. A `detail` uses the
  first row's linked part, local body names and a local camera for a close-up.
  The two sleeve arrows assume the joint runs horizontally.
- Optional `cards` append checkable one-page PDFs after the mechanical steps.
  Use a unique `id`, `section`, `title` and recipe-relative `pdf`. List each
  additional off-the-shelf item as `[label, quantity, specification, note]`
  under `stock`. Omit reused components. The watcher tracks the PDFs and
  the manifest records their hashes. [Rebuild the wiring cards](../wiring/README.md#rebuild-the-card)
  after changing their LaTeX sources.
- Validate every new edition on the bench. The renderer checks links, part
  coverage, quantities, visible anchors and render failures. Recheck clearances,
  tool access, assembly order, callouts, copy length and all physical fits.
  Exploded distances separate parts on paper and do not prove insertion paths.

## Design choices

[SolidCraft MCP](https://docs.solidcraft.io/guide/mcp.html) is useful for live
inspection. Its [CLI](https://docs.solidcraft.io/guide/cli-reference.html)
and [assembly tools](https://docs.solidcraft.io/guide/assemblies.html) already
provide the native views, placement IDs and BOM. No additional CAD plugin is
needed. [GitBuilding](https://gitbuilding.io/) offers Markdown project docs and
BOM exports. [OSH Automated Documentation](https://osh-autodoc.org/) illustrates
the visual parts list approach using a FreeCAD workbench. [Cadasio](https://www.cadasio.com/)
inspired the focused step views. This workflow keeps the SolidCraft links intact,
uses SVG leaders and sets both editions from one [Typst](https://typst.app/docs/)
layout matching [j65.sty](../j65.sty). Both use US Letter pages, one-inch
margins, centered titles, numbered figures and booktabs-style tables. Typst
includes New Computer Modern, so the guide needs no system fonts.
