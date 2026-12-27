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

## Dependency updates

Follow stable upstream releases for project dependencies and engineering
tools. Prefer automatic updates and compatibility minimums. Record actual
versions when validating a build. Keep evidence, hashes and approval gates.

## Start here

- Prefer existing software, standard file formats and maintained packages.
  Check what is already available before adding custom tools or services.
- Read README.md and docs/README.md. Start with `git status -sb`. During
  iteration run `python check.py --changed` on local edits or the affected
  engineering command. Review changed visuals directly. Do not repeat
  passing checks on unchanged inputs. Run `python check.py -q` once for
  shared changes, a major handoff or release. CI keeps the full suite.
- Use `python check.py --controller` for compile checks and
  `python check.py --controller-isolated` for disposable toolchain trials.
- Keep Rev M and its sealed evidence intact. Stage changes under build/.
  Never transfer test results to changed geometry. Preserve user work,
  physical records and release evidence. Never commit G-code or local caches.
- For CAD, read Library/README.md under SolidCraft operations first. Run
  `solidcraft-cli --version` and `solidcraft-cli skill` at the first CAD task
  and after updates. Use native SolidCraft in the existing session for live
  changes. Verify document.list. Keep dirty tabs. No external renders unless
  explicitly requested. Check installed tools, Workshop and maintained
  upstream options before building tools. Ask before replacing a solver or plugin.
- For prints, follow Print/README.md under Dispatch and tracking. Use the
  ERB 335 skill in the lab and Creality slicer MCP at home. Require explicit
  authorization, physical checks, material match and previews before start.
  Confirm the live filename and record the receipt. Never resend to fix a log.
  For ARC use `python tools/arm_lab.py` for history, `--prepare next` for
  unsent groups or `--prepare spares` only for an explicit repeat. Never
  dispatch analysis slices. Use native status tools for read-only queries.
- For guide work see docs/assembly/README.md. For Prusa release sets see
  Print/Prusa-releases.md. Keep the review and approval gates intact.

## Reviews

Neon is the sole automatic reviewer. The parent runs
`$astra-harness-audit` once when changes are ready before
baseline or release commits and major handoffs, after material Codex or
engineering-tool upgrades, repeated workflow failures or explicit requests.
Use a comprehensive baseline once, then focused audits. Resume the existing
J65-Graphite Antigravity Remote Agents conversation for interactive reviews.
Use a fresh detached cloud worktree at the requested GitHub commit each
time. Preserve the attached checkout and any outstanding proposals.
Local execution requires an explicit user request. If cloud access or
inputs are missing, report the gap and continue independent checks.

Group related iterations into one handoff. Review a design variant, mating
geometry, firmware behavior, build, release or Codex workflow when it is
ready for handoff. Skip intermediate previews, test-only edits and
documentation unless requested. One audit covers a revision, its
commit and fixes to its findings. Verify those fixes locally. They do
not trigger another audit. Skip routine printer operations, status and
minor edits.
Neon may inspect the entire tracked codebase and propose all related
fixes in the review worktree. Named files are starting points.

Continue the engineering task while Neon runs. At the next relevant
checkpoint, collect the [cloud result](docs/cloud-maintenance.md#persistent-project-review)
without waiting for a user reminder. If pending, report it briefly and
continue. Never poll or duplicate a turn. Resolve relevant findings against
the current checkout and rerun affected checks. Leave unrelated improvements
in the cloud thread for maintenance. Interrupt work only for a blocker,
an engineering risk or a decision that needs the user. Never publish or
apply a proposal automatically.

Use `sol_reviewer` only when the user explicitly requests Sol. Give it
thread context and a specific question. Reviewers never recurse.

The separately enabled Remote Agents schedule uses `graphite-cloud-audit`
in a fresh conversation per run. Skip duplicate or empty proposals. It may
open one same-repo `neon-audit/` draft PR, never change main directly.
For handoffs review the supplied patch without another Neon invocation.
Explicit local schedules follow the audit skill's local references.
All engineering, safety and publication gates remain in force.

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
For arm edits, follow Library/README.md from staging through saved-file review.
For encoder and cable fit, use `python tools/rebuild.py --encoder-fit`.
Run `--encoder` once for the finished variant. It includes the standalone
drive replay and arm checks. For other drive or interface changes repeat
the affected arm checks at handoff.
Keep the sealed Rev M evidence in Library/ARC. The source converter under
tools/migration is only for reproducing the original import.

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

Use Controller/README.md for commissioning. Never silently enable POWER_STAGE or METER_VERIFIED, raise current limits, flash hardware, purchase parts or energize motors. Verify the physical shunt and amplifier, phase mapping and protective hardware. Software constants cannot fix amplifier clipping.
Main unresolved blocker is controller headroom within budget. Treat the torque, thermal and wear models as hypotheses. Keep test data traceable. No fabricated measurements.
