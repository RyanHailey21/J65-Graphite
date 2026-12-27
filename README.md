# J65 · Rev M · ARC shoulders

Two opposed 60:1 drives replace the printed ARC arm's 30:1 base drives.
Keep the Rev K housing and cover. One 17.2 mm socket in each P09 mates
with either original 17 mm hex hub. J1 drives the upper arm and J2 drives
the crank. Both motors face outboard.

![Rev M SolidCraft assembly at STOW](docs/Assembly.png)

[Actuator](cad/J65.sc) · [STEP](cad/J65.step) · [Parts and assembly](Print/README.md) · [Print log](Print/STATUS.md) · [Revision record](reports/Revision.json)

## ARC-07 printed arm assembly guide

[Illustrated PDF](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-guide-v1/guide.pdf) · [Offline guide (ZIP)](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-guide-v1/ARC-07-guide.zip) · [Parts by step (CSV)](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-guide-v1/inventory.csv) · [Hardware totals (CSV)](https://github.com/RyanHailey21/J65-Graphite/releases/download/arc-07-guide-v1/hardware.csv)

The 27 steps cover an unloaded fit build with two preassembled Rev M drives.
Keep power disconnected. For zoom and check marks, extract the ZIP and open
`guide.html`. See the [guide sources](docs/assembly/README.md) to regenerate it.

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
| Regenerate the [illustrated assembly guide](docs/assembly/README.md) from the saved prototype | `uv run --upgrade tools/build_guide.py` |
| Update the guide on save during an editing session | `uv run --upgrade tools/build_guide.py --watch` |
| Rebuild only the two wrist plates | `python tools/printed_arm.py --wrist` |
| Refresh analysis slices from existing plates | `python tools/printed_arm.py --slice-only` |
| Check the [ERB arm print order](Library/README.md#erb-335-fit-plates) and prior transfers | `python tools/arm_lab.py` |
| Prepare and log the next unsent lab group | `python tools/arm_lab.py --prepare next` |
| Prepare and log an explicit repeat of the 81-piece PETG spare set with sorting key | `python tools/arm_lab.py --prepare spares` |
| Rehearse one plate group privately, without dispatch or logging | `python tools/arm_lab.py --verify spares` |
| Package approved [Prusa sets](Print/Prusa-releases.md) | GitHub Actions → Prusa release sets |
| Verify the [parts library](Library/README.md) and [inventory](reports/Parts.csv) | `python tools/parts.py` |
| Verify recorded evidence and generate the revision manifest | `python check.py -q` |
| Compile the controller with automatic cleanup | `python check.py --controller` |
| Replay 41 saved poses (motion only) | `python check.py --review` |
| Stage a new SolidCraft assembly and replay motion | `python tools/rebuild.py` |
| Preview automatic CAD cleanup without changing files | `python tools/build_storage.py` |
| Stage a full release with interference checks and analysis slices | `uv run --isolated --upgrade --with-requirements requirements.txt tools/rebuild.py --release` |
| Package the checked print set | `python tools/package_print.py` |

Rebuilds keep the two newest completed previews per revision and mode.
Add a `.keep` file inside a preview to pin it. See [build storage](docs/README.txt)
for release archives and exclusions.

Lab preparation saves G-code, previews and preflight results. It publishes the
slice log on synchronized `main`. Add `--local` to log without publishing.

[drive.py](cad/drive.py) owns the revision, shared dimensions and part names.
[make.py](cad/make.py) places linked parts and defines motion. In SolidCraft select **Joint**
for motion or **Axial stack** for the exploded view. See the
[revision procedure](docs/README.txt) before promoting changes.

GitHub Actions runs offline checks on pushes and pull requests and attaches
a manifest to each successful run. Git history preserves superseded geometry.
[Rev E and the previous experiments](https://github.com/RyanHailey21/J65-Graphite/tree/dab4d5f)
use different hardware. Their FEA, prices and print instructions do not apply.

## Codex workflow review

Keep [project instructions](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
short. Link specialized procedures from the task table above. Keep
[skills](https://learn.chatgpt.com/docs/build-skills) in `.agents/skills/`
and [Codex reviewers](https://learn.chatgpt.com/docs/agent-configuration/subagents)
in `.codex/agents/`. The separate `.agents/agents/` profile belongs to Antigravity.

Check [MCP configuration](https://learn.chatgpt.com/docs/extend/mcp) with
`codex mcp list` after setup changes. Confirm the needed tool is available
in the current session. Use SolidCraft live for desktop edits and its CLI for
isolated builds. Keep machine paths, credentials and printer connections
outside Git. Review service access on the host before adding another server.

[AGENTS.md](AGENTS.md) instructs parent Codex to run the
[Neon audit skill](.agents/skills/astra-harness-audit/SKILL.md) at major
checkpoints, relevant tool upgrades and repeated workflow failures.
Gemini Neon actively improves the CAD representations, codebase and Astra
harness via the [Antigravity agent](.agents/agents/astra-harness-auditor.md).
Astra reviews the candidate patch, integrates accepted improvements and
validates them. Neon can follow dependencies throughout the tracked repository
and propose multiple fixes in one audit. Request [Sol](.codex/agents/sol_reviewer.toml)
explicitly for a second opinion with conversation context.

### Cloud reviews

Open [Antigravity](https://antigravity.google.com/) and select **J65-Graphite**
→ **J65-Graphite - Neon reviews**, or run `agy agentview --remote-agent`.
The conversation, compaction and Neon tool execution live in Remote Agents.
The attached GitHub checkout cannot see unpublished local changes. Verify
the target commit on every review. See [cloud setup](docs/cloud-maintenance.md).

### Optional local runner

Use only when explicitly requested. Local conversations have separate history.

On the Windows execution host, install and sign in to the Antigravity CLI,
then from the repository root verify discovery and test the runner:

```powershell
agy --version
agy agents
python -m unittest discover -s tests -p test_neon_audit.py
```

Confirm the local CLI recognizes the auditor and its sandbox/model flags
before the first real audit. Start a fresh Codex conversation in Graphite
and ask it to use `$astra-harness-audit` for the initial baseline, or run
the isolation runner directly:

```powershell
python tools/neon_audit.py --mode baseline --focus "Improve CAD context, workflow latency and discoverability"
```

Interactive runs take a snapshot and return a run ID. Continue working.
Use `python tools/neon_audit.py --status` for the latest result or append a run ID.
Local audits share one Antigravity conversation per Git clone across linked
worktrees. Antigravity handles compaction. Git supplies changed paths since
the last verified audit. Only the conversation ID and snapshot tree are
saved in the common Git directory's `j65-neon.json`. An overlapping audit
cannot use that conversation. Add `--fresh` to replace missing or unwanted
history after a successful audit. Separate clones and remote jobs have
independent histories.
A worker stops after 45 minutes without an AGY event. `--minutes N` sets an
optional total deadline. `--foreground` waits in scripts that require the result.

For a focused review use `--mode change` and name the files and checks in
`--focus`. The runner supplies absolute paths and verifies
the agent, model, permission mode and a completion line from the detached
workspace. Check the actual findings and test results before integration.
On failure inspect `agy.json`, `agy.stderr.txt` and any partial review.

The direct command only stages a candidate in an isolated worktree. Codex
must inspect, integrate and validate it. Review archives remain in ignored
`build/neon-audits/`, including the full JSON response, conversation ID,
review and patch. Open the archive from Antigravity's file panel; native
headless conversations can be inspected in Agent View where supported.
Do not commit archives. Routine print updates and Git commands outside
Codex do not trigger the review workflow.

### Scheduled maintenance

For maintenance and engineering work across computers, use the
[cloud setup and handoff](docs/cloud-maintenance.md). The native subscription
lane uses Antigravity Remote Agents to propose improvements and Codex Cloud
to review and prepare accepted edits. Direct CLI dispatch is opt-in only after
a two-conversation login and model smoke test. The separate API-billed GitHub
Action is optional and stays disabled when using the native lane. Never merge
main automatically; review the integration and its CI checks.

For Windows-only local maintenance:

Prefer [Antigravity-owned scheduled audits](.agents/skills/astra-harness-audit/references/antigravity-sidecar.md).
Its native sidecar starts Neon directly, then launches Astra immediately
when there are candidate changes. The review happens in a detached
worktree; the accepted delta, reports and logs remain in an ignored local
archive. Neither agent automatically publishes or merges.

After a successful manual audit, use a dedicated clean launcher checkout
with both signed-in CLIs. Test the handoff and enable the sidecar in
Antigravity's Automations view:

```powershell
python -m unittest discover -s tests -p "test_neon*.py"
python tools/neon_sidecar.py --ref HEAD
python tools/neon_sidecar.py --install-sidecar
```

The last command creates the disabled scheduler config, default daily at
9 AM local time, with a broader Monday audit. It fetches remote main
before scheduled runs; merge this configuration to main first, or use the
documented draft-test ref. Complete the Windows smoke test before enabling.
The [Codex-initiated schedule](.agents/skills/astra-harness-audit/references/scheduled-maintenance.md)
is an alternative; do not enable both.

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
