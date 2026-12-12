# J65 project instructions

Preserve the user's design constraints unless explicitly changed.

- Pure single-stage cycloidal robot joint. No belts or other reductions. Keep the supplied 5010 360 KV motor and one motor AS5600 with manual homing.
- Target 5 N·m continuous at the joint. Use 5 rpm as the moving design point and test hold separately. No continuous rating has been verified.
- PETG with 0.4 mm nozzle. Favor low mass, easy assembly, few parts, four 6005ZZ bearings and standardized M3 hardware. Preserve mating interfaces.
- Aim below $60 for one unit using whole packs. Prefer Amazon and fast shipping to the destination. Separate supplied items, taxes and freight. Never present old prices as current.
- Keep replies concise. Report evidence, assumptions and unresolved constraints.

## Documents

Use the arXiv-style LaTeX layout in docs/j65.sty for new and revised reports.
Lead with the result. Include only necessary evidence, assumptions and limits.
Keep Markdown instructions brief. Rebuild reports with `python tools/review.py`.
Use `--solve` only to replay the fixed P08 case. Geometry changes require new inputs.

## Workflow

Before building custom tools, always check installed capabilities, current
official documentation, the SolidCraft Workshop and maintained upstream
projects. Verify release compatibility and test the relevant operation on
a copy. Reuse a maintained tool where it meets the need. Document any gap
and check with the user before writing a replacement solver or plugin.

For actual print jobs, after a successful production slice run
`python tools/print_status.py sliced "<output file>"`. After a confirmed
upload run `python tools/print_status.py sent "<output file>" --printer "<name>"`.
Use the same file for both hooks, including when using MCP tools. Skip analysis
slices and failed or uncertain transfers. These hooks and manual refreshes
automatically commit and push Print/STATUS.md on synchronized main. Use
`--local` before a subcommand for a private update. If publication fails,
check Git and publish only the pending status change.
Never resend a job to fix a tracking error.

Use the existing SolidCraft session and native MCP for visual edits and inspection.
Use SolidCraft's native MCP or CLI for CAD, assemblies, exploded views, sections,
animations and renders. Use FieldCraft for structural FEA and SolidCraft's
TopOpt plugin for topology studies. See variants/Compact65/fea/README.md.
Check geometry and load mapping for every revision. Never reuse a fixed
mesh on a changed design or promote an optimization without validation.
Use Blender or another external renderer only when the user explicitly requests
an external renderer or a higher-end, more computationally expensive render.
A request for better visuals alone stays in SolidCraft. Avoid unnecessary
rendering dependencies and duplicate assets in the repository.

Graphite is the baseline in variants/Graphite/J65-Graphite.sc and Print/.
Use python check.py --review for fast saved-file motion checks without collisions.
Rebuild after generator changes. Use python variants/rebuild.py --release before
promotion and follow docs/README.txt.

1. Read README.md and docs/README.txt. Run python check.py from this directory before and after edits. It checks recorded results, not live geometry. If a tool is absent, describe exactly which checks remain.
2. cad/make.py generates cad/J65.csv and cad/J65.json with cad/palette.py. Numeric topology, profile seams, hole patterns, crank, motion links and firmware ratio must agree. Rev E is 65 lobes, 66 lands, 0.60 mm eccentricity, 0.18 mm relief. Match P01, P04, P07 and P08. Do not mix earlier revisions.
3. Rebuild in a separate working copy. After CAD changes regenerate STEP, SC, motion study, meshes, fit trials, curvature, contact and slice reports. Review the actual outputs before replacing baseline files. Keep any stale evidence clearly marked. Update tests for intentional specification changes only.
4. Use the project guide for commissioning. Never silently enable POWER_STAGE or METER_VERIFIED, raise current limits, flash hardware, purchase parts or energize motors. Verify the physical shunt and amplifier, phase mapping and protective hardware. Software constants cannot fix amplifier clipping.
5. Main unresolved blocker is controller headroom within budget. Treat the torque, thermal and wear models as hypotheses. Keep test data traceable. No fabricated measurements.
