---
name: graphite-cloud-audit
description: Use only in the explicitly enabled J65-Graphite Antigravity Remote Agents schedule to submit one bounded draft proposal. Skip interactive work, local reviews and other schedules.
---

# Scheduled Neon producer

Use only in the explicitly enabled J65-Graphite Remote Agents automation,
with verified Gemini 4 Neon Extra/Extra High when the account and scheduler
expose it. If the model/effort cannot be verified, report the limitation; do
not claim the audit was run with that model. Read the auditor profile at
`.agents/agents/astra-harness-auditor.md` and follow its engineering mission.
This is not the desktop sidecar or the Codex-initiated audit runner.

1. Start with a fresh remote conversation and a clean checkout of current
   `main` using the connected GitHub repository. Confirm the expected repo
   and source revision. Do not modify the user's existing branches or any
   unrelated shared workspace. Check existing open `neon-audit/` proposals
   with the GitHub plugin to avoid duplicate work and redundant reviews.
2. Run the recorded offline baseline `python3 check.py -q`. Inspect current
   official Codex, MCP, Antigravity and CAD tooling documentation; separate
   upstream changes from installed/local capabilities. On Mondays broaden
   the audit to geometry discovery/context, source-of-truth representations,
   tests, skills, software design and human navigation. Other days focus on
   actionable changes, recurring failures, compatibility and proven latency
   improvements. Never invent work. No hardware, live CAD, global installs,
   credentials, personal MCP configs or permission changes.
3. Create a unique new `neon-audit/YYYYMMDD-short-topic` branch in this remote
   checkout. Inspect the entire tracked codebase as needed. The following
   restrictions apply to edits in this automated draft PR. Implement improvements,
   measure representative before/after behavior, inspect the diff and run
   offline checks. Do not change sealed
   geometry, native CAD, controller firmware, release evidence, `tools/`,
   `docs/assembly/`, CI/handoff controls, authentication/config keys or
   safety guarantees. Keep high-risk
   recommendations in the conversation for separate human review.
4. Before committing, generate a binary-safe patch of intended changes
   (include intended new files with `git add -N -- PATH` if needed):

   ```bash
   mkdir -p build/neon-remote
   git diff --binary --full-index --no-ext-diff --no-textconv HEAD > build/neon-remote/candidate.patch
   python3 tools/graphite_cloud_handoff.py build/neon-remote/candidate.patch
   git diff --check
   python3 check.py -q
   ```

   If there is no actionable delta, a pending equivalent PR, an ambiguous
   permission, a failed gate or missing required evidence, stop and report.
   Do not route around the gate by renaming protected files or weakening checks.
5. The enabled cloud schedule explicitly authorizes one narrow publication:
   stage only the vetted files, commit on the new `neon-audit/` branch, push
   that branch to the connected J65-Graphite repo, and use the authenticated
   GitHub plugin to open one **draft** PR targeting `main`. Include the exact
   source revision, focused objective, measured improvements, tests actually
   run, remaining limits and (if available) the remote conversation link.
   Do not send raw logs, secrets or unrelated personal material. Do not open
   a PR for no changes. Do not request a second Neon review or merge/push main.
6. Link the source PR and exact committed head in the Antigravity result.
   Use **one** handoff lane only. For the native subscription lane, the owner
   must have first verified the two-conversation smoke test in
   `docs/cloud-maintenance.md` and enabled `GRAPHITE_CODEX_DIRECT_ENABLED=1`
   in the remote project's environment. Check for a prior dispatch for the
   same PR/head using the owner's PR discussion and existing Codex tasks;
   if uncertain, stop instead of starting a duplicate. Then run exactly once:

   ```bash
   python3 tools/graphite_cloud_codex.py dispatch --pr PR_NUMBER --head FULL_COMMIT_SHA
   ```

   Substitute the actual numeric PR and full committed SHA, not PR text.
   This uses the official CLI and a saved ChatGPT login to request an Astra
   task in the explicitly configured Codex Cloud environment. It never logs
   in, handles credentials, falls back to APIs, or grants extra permissions.
   The task independently evaluates and prepares unstaged accepted edits if
   supported; report its thread ID and limitations on the owner-authored PR.
   No unattended publication from this experimental CLI lane; review the
   visible task, verify the model, and publish a separate draft with CI.
   On missing auth, a timeout, or unclear completion, report and stop.
   Never retry automatically, enable the paid workflow, or merge main.
   If native dispatch is disabled, leave the PR for native Codex review and
   manual Astra integration, unless the owner separately enabled the paid
   GitHub Action lane (`astra-neon-handoff.yml`). That lane publishes a
   separate draft on `astra-integrated/` only after independent checks.
   Human review, normal CI and live engineering qualification remain required.

This procedure only loosens the original auditor's no-publish rule for the
single authorized draft proposal; it does not authorize global tool changes,
merges, unsafe actions or extra credentials. Keep permission settings narrow.
