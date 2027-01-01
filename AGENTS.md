# J65 project instructions

Preserve the user's design constraints unless explicitly changed.

- Pure single-stage cycloidal robot joint. No belts or other reductions. Keep the supplied 5010 360 KV motor and one motor AS5600 with manual homing.
- Target 5 N·m continuous at the joint. Use 5 rpm as the moving design point and test hold separately. No continuous rating has been verified.
- PETG with 0.4 mm nozzle. Favor low mass, easy assembly, few parts, four 6005ZZ bearings and standardized M3 hardware. Preserve mating interfaces.
- Aim below $60 for one unit using whole packs. Prefer Amazon and fast shipping to the destination. Separate supplied items, taxes and freight. Never present old prices as current.
- Minimize whole-pack cost, distinct commercial off-the-shelf (COTS) specifications and material per joint. Prefer stocked sizes. Compare against the previous revision with the same slice settings and explain increases. Track purchased pieces separately from distinct specifications. A smaller quantity saves money only if it reduces the purchase.
- Keep replies concise. Report evidence, assumptions and unresolved constraints.
- Prefer SolidCraft Standard Parts when specification and fit match. Reuse one linked design per spec. Name components and bodies by size and type (`M3x6 button head`), record the standard or part number, and label custom fit models.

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
- Read cad/AGENTS.md for design, Library, integrated arm, staging and release work.
  Use the live SolidCraft session for desktop edits and preserve dirty tabs.
- Read Print/AGENTS.md before printer work. Require authorization, on-site checks,
  material match and previews. Never resend to fix a log or dispatch analysis slices.
- Read Controller/AGENTS.md for firmware, bench commands and OTA. Never start motion
  during a flash or telemetry check.
- For guide work see docs/assembly/README.md. For Prusa release sets see
  Print/Prusa-releases.md. Keep the review and approval gates intact.

## Reviews

Neon is the sole automatic reviewer. The parent runs `$astra-harness-audit`
once per milestone for baseline or release commits, major handoffs, material
tool upgrades, repeated workflow failures or explicit requests. Skip previews,
routine work, minor edits, tests and docs unless requested. Use one baseline,
then focused turns in the persistent J65-Graphite cloud thread. Follow the
[skill](.agents/skills/astra-harness-audit/SKILL.md) for detached worktrees,
verification and collection. Continue work during review. No local fallback,
polling, duplicate turns, automatic application or publication.

Use `sol_reviewer` only on explicit request with context and a specific question.
Reviewers never recurse. The enabled [schedule](docs/cloud-maintenance.md#scheduled-proposals)
uses `graphite-cloud-audit` in a fresh conversation, skips duplicates and
empty proposals, and may open one same-repo `neon-audit/` draft PR. Never
change main directly. Review handoffs without another Neon invocation.

## Code Review Rules

Preserve sealed Rev M, verification, release digests and approval gates.
Use one active design and the next sequential revision for physical actuator
changes. Review per-joint costs and mass with matching settings. Never reuse
physical evidence on changed geometry. Keep motor-capable profiles out of Git.

Use Controller/README.md for commissioning. Never silently enable POWER_STAGE or METER_VERIFIED, raise current limits, flash hardware, purchase parts or energize motors. Verify the physical shunt and amplifier, phase mapping and protective hardware. Software constants cannot fix amplifier clipping.
Main unresolved blocker is controller headroom within budget. Treat the torque, thermal and wear models as hypotheses. Keep test data traceable. No fabricated measurements.
