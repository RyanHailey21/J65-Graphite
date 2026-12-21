# J65 project instructions

Preserve the user's design constraints unless explicitly changed.

- Pure single-stage cycloidal robot joint. No belts or other reductions. Keep the supplied 5010 360 KV motor and one motor AS5600 with manual homing.
- Target 5 N·m continuous at the joint. Use 5 rpm as the moving design point and test hold separately. No continuous rating has been verified.
- PETG with 0.4 mm nozzle. Favor low mass, easy assembly, few parts, four 6005ZZ bearings and standardized M3 hardware. Preserve mating interfaces.
- Aim below $60 for one unit using whole packs. Prefer Amazon and fast shipping to the destination. Separate supplied items, taxes and freight. Never present old prices as current.
- Minimize whole-pack cost, distinct commercial off-the-shelf (COTS) specifications and material per joint. Prefer stocked sizes. Compare against the previous revision with the same slice settings and explain increases. Track purchased pieces separately from distinct specifications. A smaller quantity saves money only if it reduces the purchase.
- Keep replies concise. Report evidence, assumptions and unresolved constraints.

## Documents

Use the arXiv-style LaTeX layout in docs/j65.sty for new and revised reports.
Lead with the result. Include only necessary evidence, assumptions and limits.
Keep Markdown instructions brief. Use fresh analysis inputs for each geometry revision.

## Workflow

### Automatic Neon improvement audit

The parent Codex agent must use the `$astra-harness-audit` skill before
baseline or release commits and major revision handoffs, after material
Codex or engineering-tool upgrades, after repeated workflow failures,
during scheduled maintenance passes, and when explicitly requested. At the
first major checkpoint use a
comprehensive baseline if none has been completed in this checkout.
Otherwise use a focused audit. Run once per checkpoint when changes are
ready, before Sol review; skip routine printer/status tasks and minor edits.
Reviewers must never invoke the audit recursively. Scheduled maintenance
follows the skill's scheduled maintenance reference, including its no-change
skip rule and isolation constraints. For an Antigravity-initiated handoff,
Astra must review and integrate the supplied patch in the designated review
worktree without invoking Neon again; the completed audit already covers
that checkpoint. Preserve the original Sol review requirements.
For the explicitly enabled Antigravity Remote Agents schedule, use the
`graphite-cloud-audit` skill. Its narrow authorization covers one same-repo
`neon-audit/` draft proposal, not direct changes to main. The cloud Astra
handoff reviews it without recursively invoking Neon. All native engineering
and safety gates remain in force.

Neon actively makes improvements in a detached audit worktree. The parent
inspects and integrates only verified changes, reruns affected checks and
preserves existing geometry, safety and publication constraints. Use
`tools/neon_audit.py` via the skill. If AGY or its permitted runtime is
unavailable, report the gap and continue local verification.

### Automatic Sol review

The parent Codex agent must spawn the project subagent `sol_reviewer` with
the current thread context before making a baseline or release commit and
before handing off a major revision, even when no commit is requested.
Major revisions include new design variants, changes to mating geometry or
firmware behavior, and changes to build, release or Codex workflows.

Run once after the applicable Neon audit has been integrated. Give Sol the
affected paths and relevant Neon results; ask it to independently validate
the integrated changes against current OpenAI guidance, fix remaining
workflow issues and verify its edits without repeating the full audit. Wait for the result, inspect the diff and rerun affected checks
before committing or handing off. One review covers the same revision and
its commit. Skip status-only updates, routine printer operations and minor
edits. Subagents must never trigger this review. If Sol is unavailable,
report the gap and perform the workflow review in the parent.

### Tools and operations

At the first SolidCraft task in a session and after an update, run
`solidcraft-cli --version` and `solidcraft-cli skill`. Read the relevant
bundled guides with `solidcraft-cli skill NAME [FILE]` or MCP
`skill_reference`. Before scripting, read solidcraft-modeling and its
reference.md. Use live `find_commands` with detail or
`solidcraft-cli commands --id ID` for exact parameters. Avoid copying
guides into the repo. Reuse discoveries within the same build.

After an update, reconnect stale MCP sessions, verify `document.list`
against the intended desktop and check the official release notes for
affected features. For plugin work, inspect `plugin.list` and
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

Use the ERB 335 printer skill for lab jobs and the Creality slicer MCP for
home printer status and dispatch. Check the target printer, material and
slice preview. Confirm the live filename after a requested start.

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

## Reusable parts

Check reports/Parts.csv and SolidCraft's standard parts before modeling hardware.
Run `python tools/parts.py` to verify linked sources and inventory.
Preserve existing links. See Library/README.md for fit-model limits.

## Integrated arm

Keep cad/ARC.sc as the Rev M physical baseline. Use `python tools/printed_arm.py`
for the current prototype or add `--wrist` for the two gripper plates.
The builder owns placement, supports, analysis slices and packaging. Open
the resulting 3MF as a project. Reuse `--slice-only` for staged meshes
after profile changes. Do not dispatch the comparison G-code.
For ARC lab prints, run `python tools/arm_lab.py` for transfer history and
`--prepare next` for the next unsent group. Add `--local` to record slices
without a Git commit or push. Use `--verify` for temporary checks without
logging. Follow the ERB preview, on-site and receipt steps above.
Sent does not confirm a usable print.
For arm edits, follow Library/README.md from staging through saved-file review.
Repeat the arm checks after changing either drive or its interfaces.
Keep the sealed Rev M evidence in Library/ARC. The source converter under
tools/migration is only for reproducing the original import.

## Revision control

Read README.md and docs/README.txt. Run `python check.py -q` before and after edits.
At each design handoff, review the per-joint metrics from `python check.py`.
Follow the per-joint requirements in docs/README.txt.
Keep one active design. Preserve part IDs. Keep earlier geometry in Git history.
For physical changes to the actuator or its mounts, use the next sequential
revision and a specific change in cad/drive.py. Edit actuator parts in
Library/ and actuator placements in cad/make.py. Stage the actuator with
`python tools/rebuild.py` and check its saved kinematics with `python check.py --review`.
Before promoting an actuator release, run `python tools/rebuild.py --release`
and inspect its outputs.
Follow docs/README.txt for sealing and evidence. Never transfer physical results
to changed geometry. Record only observed results with their build and source.
Tie prototype material assignments to the build record. Keep the PETG design
target and document which properties are estimates before using them in analysis.

Use Controller/README.md for commissioning. Never silently enable POWER_STAGE or METER_VERIFIED, raise current limits, flash hardware, purchase parts or energize motors. Verify the physical shunt and amplifier, phase mapping and protective hardware. Software constants cannot fix amplifier clipping.
Main unresolved blocker is controller headroom within budget. Treat the torque, thermal and wear models as hypotheses. Keep test data traceable. No fabricated measurements.
