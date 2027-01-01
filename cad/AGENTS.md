# Design and release procedures

- For CAD, read Library/README.md under SolidCraft operations first. Run
  `solidcraft-cli --version` and `solidcraft-cli skill` at the first CAD task
  and after updates. Use native SolidCraft in the existing session for live
  changes. Verify document.list. Keep dirty tabs. No external renders unless
  explicitly requested. Check installed tools, Workshop and maintained
  upstream options before building tools. Ask before replacing a solver or plugin.

## Reusable parts

Check reports/Parts.csv and SolidCraft's standard parts before modeling hardware.
Run `python tools/parts.py` to verify linked sources and inventory.
Preserve existing links. See Library/README.md for fit-model limits.

## Integrated arm

For the planetary arm run `python tools/planetary_arm.py`. After verification
it opens the new stage, checks links and retires clean, unchanged previews.
Use `--sync` to reconnect without rebuilding. Keep dirty or unrelated tabs.

Keep cad/ARC.sc as the Rev M physical baseline. Use `python tools/printed_arm.py`
for the current prototype or add `--wrist` for the two gripper plates.
The builder owns placement, supports, analysis slices and packaging. Open
the resulting 3MF as a project. Reuse `--slice-only` for staged meshes
after profile changes. Do not dispatch the comparison G-code.
For arm edits, follow Library/README.md from staging through saved-file review.
For encoder and cable fit, use `python tools/rebuild.py --encoder-fit`.
Run `--encoder` once for the finished variant. It includes the standalone
drive replay and arm checks. For other drive or interface changes repeat
the affected arm checks at handoff.
Keep the sealed Rev M evidence in Library/ARC. See Library/README.md for the archived import procedure.

## Revision control

At each design handoff, review the per-joint metrics from `python check.py`.
Follow the per-joint requirements in docs/README.md.
Keep one active design. Preserve part IDs. Keep earlier geometry in Git history.
For physical changes to the actuator or its mounts, use the next sequential
revision and a specific change in cad/drive.py. Edit actuator parts in
Library/ and actuator placements in cad/make.py. Stage the actuator with
`python tools/rebuild.py` and check its saved kinematics with `python check.py --review`.
Before promoting an actuator release, run the full release command in README.md
and inspect its outputs.
Follow docs/README.md for sealing and evidence. Never transfer physical results
to changed geometry. Record only observed results with their build and source.
Tie prototype material assignments to the build record. Keep the PETG design
target and document which properties are estimates before using them in analysis.
