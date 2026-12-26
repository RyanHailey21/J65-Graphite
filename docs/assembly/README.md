# Illustrated assembly guides

Download the [ARC-07 guide](https://github.com/RyanHailey21/J65-Graphite/releases/tag/arc-07-guide-v1)
or build it locally. Open `guide.html` for keyboard navigation, zoom and local check marks.
Keep `guide.pdf` and `inventory.csv` beside it for downloads. `guide.json` records
the model hash, software versions and CAD label points. Local builds write to
`build/guide/`. Keep the render cache private when sharing a build.

## Build

Use SolidCraft CLI (tested with 0.68.0), Python 3.11+ and uv. The pinned
script dependencies include the Typst compiler. First use needs network access.

- `python tools/printed_arm.py` generates the guide after the full ARC checks
  and analysis slices. A custom stage writes its own `guide/` folder.
  Wrist-only, CAD-only, slice-only and `--skip-guide` builds skip this step.
- `uv run tools/build_guide.py` uses the saved ARC prototype without rebuilding
  or reslicing. From a clean checkout stage it via `python tools/printed_arm.py --cad-only`.
- `uv run tools/build_guide.py --watch` listens for local saves until Ctrl+C.
  Refresh the reader after a successful build. Refresh stale links in CAD and
  save the assembly first. Reading source code edits requires restaging CAD.
  Avoid running a watcher and a full build into the same output at once.

## Reuse

Copy `arm.yaml`, replace its metadata and steps, then run
`uv run tools/build_guide.py --model path/to/model.sc --recipe path/to/steps.yaml --out build/example`.
Use a separate output per design. Use `--jobs 1` on a low-memory host.
The saved assembly needs named components. Inspect `cache/assembly.json` locally
for the component tree, link paths and BOM. This cache can contain absolute paths.

- `modules` names purchased or prebuilt assemblies counted once per placement.
  J1 and J2 include the frame screws. Follow [Rev M](../../Print/README.md)
  for drive internals. Each split printed link is a kit of two halves and one
  sleeve. Counts describe CAD placements, not loose pieces or purchase packs.
- Each step has a unique `id`, `section`, short `title`, `do`, `check` and
  one to seven `add` rows. Keep sections contiguous. Each row contains a
  component definition path, expected quantity, display name and optional
  exploded displacement in world millimeters. Quote wildcards. Use one
  definition per row for an accurate thumbnail. Counts come from placements.
  To select a particular instance, append its occurrence name (`End/Bolt@Bolt:2`).
  SolidCraft colors by body name. Keep other copies of the highlighted
  definition out of the same step's installed context.
- `show` references earlier step IDs or individual rows such as `deck.A`.
  `view` accepts a saved view or native camera object. A `detail` uses the
  first row's linked part, local body names and a local camera for a close-up.
  The two sleeve arrows assume the joint runs horizontally.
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
