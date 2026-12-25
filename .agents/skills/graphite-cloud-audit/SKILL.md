---
name: graphite-cloud-audit
description: Run an Antigravity Remote Agents maintenance audit in J65-Graphite and submit a draft for independent Astra review.
---

# Scheduled Neon audit

Use in the owner's J65-Graphite Remote Agents project. Select Gemini 4 Neon
Extra or Extra High when available and report the actual model and effort.
Follow the engineering mission in `.agents/agents/astra-harness-auditor.md`
and the revision rules in `AGENTS.md`.

1. Start from current `main` in a fresh remote checkout. Verify the source
   revision and check open `neon-audit/` PRs for equivalent work.
2. Run `python3 check.py -q`, inspect current official guidance, and act on
   demonstrated problems. Use available workspace tools, MCP, browser and
   normal workspace dependency installs. On Mondays, broaden the review to
   CAD representations, source discovery, tooling, skills, MCP, CI and
   recurring workflow cost. These areas are also in scope on other days
   when there is a concrete reason to investigate them.
3. Implement and test focused changes on a new
   `neon-audit/YYYYMMDD-short-topic` branch. Use native CAD and applicable
   engineering checks on staged copies. Propose changes to native CAD or
   engineering workflows under the revision process, preserving the sealed
   baseline and its evidence. Inspect the full intended diff and run
   `git diff --check`, the baseline and affected tests. Record observed
   checks, benefits and any gaps.
4. When the audit produces a justified change, the enabled schedule
   authorizes one same-repo draft PR targeting `main`. Stage the intended
   files, commit and push only the proposal branch, and open the draft via
   the connected GitHub account. Include the base and head SHAs, rationale,
   evidence, limits and the conversation link if available. Keep credentials
   and unrelated data out of the proposal. Leave main and release promotion
   to the normal review process.
5. Use native Astra review for the proposal. Broad changes that the
   automated patch gate does not accept still belong in the draft for
   independent native review. Use the Codex PR review integration or an
   Astra Cloud task for those changes. If automatic PR review has not started,
   request it once with an `@codex review` comment on the proposal. Follow the
   normal Sol, CI and engineering checks.
6. For proposals eligible for the bounded CLI handoff, the owner may enable
   it after the documented sign-in persistence test. With
   `GRAPHITE_CODEX_DIRECT_ENABLED=1`, check for an existing task for the
   PR/head and dispatch once:

   ```bash
   python3 tools/graphite_cloud_codex.py dispatch --pr PR_NUMBER --head FULL_COMMIT_SHA
   ```

   Use the exact draft PR number and committed SHA. Link the thread if the
   CLI returns one. If dispatch is disabled, stops at the patch gate, or
   has an uncertain outcome, keep the draft available for native review.
   Check for the original task before initiating another. See
   `docs/cloud-maintenance.md` for the keyless setup.
