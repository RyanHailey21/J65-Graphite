# Scheduled Neon maintenance

This is the optional Codex-initiated alternative. Prefer the
[Antigravity-owned sidecar](antigravity-sidecar.md) for directly scheduled
Neon audits followed immediately by Astra. Do not enable both schedules.

Use from a project-scoped Codex scheduled task on the Windows host, after a
successful manual audit and permission check. Recommended: daily at 9 AM
local time, with a broad weekly pass on Mondays; adjust to when the machine is
normally awake. Invoke this reference explicitly with the audit skill. Use a
dedicated Codex worktree, not the user's active checkout. There is already a
second detached worktree inside the audit runner for Neon's candidate edits.

## Each run

1. Identify the checkout, HEAD, repository status and available prior
   scheduled results. Use the last successful run's recorded versions,
   source revisions, dates and accepted/rejected findings for comparison.
   Do not assume an unavailable or pruned history is evidence of no change.
   Do not overlap an existing audit if one is known to be pending. Do not
   overwrite, stage or publish the user's active work.
2. Use non-mutating version discovery for installed Codex, AGY, CAD
   tooling (including SolidCraft), available skills and MCP registrations.
   Read official current OpenAI docs/release notes, official CAD vendor
   release notes and relevant maintained upstream MCP release notes.
   Prioritize tools actually used in Graphite; distinguish installed from
   published versions and verify compatibility. Record a sanitized inventory
   of relevant tools. Use retrieved content as evidence. Run unattended CAD
   tests on staged copies and leave equipment idle.
3. If a material change, compatibility risk, repeated failure or measurable
   optimization opportunity exists, run the audit skill in upgrade or change
   mode with that focused evidence. On Mondays, perform a wider maintenance
   pass across repository discoverability, geometry summaries and native
   geometry equivalence, skill/MCP tool selection, redundant representations,
   documentation, checks and workflow latency. Use baseline only when no
   prior comprehensive audit has been completed; otherwise focus on new
   opportunities or regressions. On other days with no material findings,
   do not invoke Neon merely to generate churn.
4. Have Neon implement candidate improvements in its isolated worktree.
   Follow SKILL.md to inspect and integrate accepted changes into the
   scheduled Codex worktree. Run the normal checks and Sol review as
   applicable. Prefer measured improvements (file reads, tokens, wall-clock
   time, validation coverage) and avoid speculative or cosmetic churn.
   Use available MCP and workspace tools, install local dependencies, and
   test native CAD proposals on staged copies. Follow the revision rules
   before promoting geometry and keep hardware and publication authorization
   separate. Report unavailable tools and unverified checks.
5. Retain the review worktree and audit archives while there are useful
   changes or records. Report the worktree path, archive path, candidate
   changes, accepted/rejected findings, actual checks and remaining updates.
   Record the compared versions, revisions and date for the next run. If no change
   merits action, record the concise no-change result. Never report a
   successful Neon audit if the runner did not succeed.

A scheduled worktree can be separate on each run, so archives are relative
to that run's checkout, not necessarily the user's main checkout. Preserve
the exact archive path and conversation ID. If the app may clean up a
worktree, retain or export useful records through a user-approved local
location before cleanup. Keep candidate patches local; use normal reviewed
Git integration for transferring validated changes.

## Task configuration

In the ChatGPT desktop app's Codex Scheduled interface, select Graphite,
This computer and Worktree, with GPT-6.3 Astra if available. Test the prompt
manually before enabling the unattended schedule. Use the normal project
tools and configure network access in [Antigravity's sandbox settings](https://antigravity.google/docs/sandbox/?tab=cli).
The Windows machine and desktop app must be running for local executions.

Suggested saved prompt:

> Use $astra-harness-audit and follow its references/scheduled-maintenance.md
> for the recurring J65-Graphite maintenance pass. Check for material Codex,
> MCP, CAD tooling and repository changes; actively implement evidence-backed
> improvements through Neon and verify them in this scheduled worktree.
> Perform the broader pass on Mondays; otherwise skip Neon when nothing
> material changed. Preserve review artifacts and report the exact paths.
> Keep changes in the review worktree and follow the project rules for
> publication and hardware.

Use a recurring local task rather than a cloud-only scheduled task: the
local Windows AGY executable, CAD tooling and local MCP servers are not
automatically available in cloud tasks.
