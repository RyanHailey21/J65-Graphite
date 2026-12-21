# Antigravity-owned scheduled audits

For unattended operation without the Windows host, use the separate
[cloud handoff](../../../../docs/cloud-maintenance.md) instead. Do not run
both recurring schedules for the same repository.

Preferred when Neon should initiate regular maintenance rather than Codex.
The Antigravity desktop app's native sidecar scheduler starts the trusted
repository runner. The runner uses the existing isolation code to invoke
Gemini 4 Neon Extra High directly through AGY and launches GPT-6.3 Astra via
`codex exec` only when Neon produces a candidate patch.

## Setup (Windows)

After the first successful interactive Neon audit, use a dedicated clean
Graphite launcher checkout. Install/sign in to both CLIs, ensure both are on
PATH for the Antigravity desktop process and have a current compatible Git
and Python. Keep your normal engineering checkout separate. Review the
scripts and the unattended workspace permissions before enabling anything.

```powershell
agy --version
codex --version
python -m unittest discover -s tests -p "test_neon*.py"
python tools/neon_sidecar.py --ref HEAD
```

The test invocation creates real review work in a detached worktree using
the checked-out revision. Inspect the output and confirm model selections,
sandbox access, actual tests and both CLIs' authentication. Resolve failures
without disabling the sandbox or granting broad permissions. The unit tests
use mocked CLIs; they do not substitute for this Windows smoke test.

Once verified, after merging this setup to main, install the native sidecar:

```powershell
python tools/neon_sidecar.py --install-sidecar
```

This creates `%USERPROFILE%\.gemini\config\sidecars\j65-graphite-neon\sidecar.json`
with absolute paths to the current Python executable and runner, using
Antigravity's documented schedule builtin. It will not modify an existing
sidecar or automatically enable it. Open Antigravity's Automations view and
review/enable Graphite Neon maintenance. The default is 9 AM local computer
time every day; a Monday run is broader. To test the draft branch before
merging, install with `--ref HEAD` (that tracks the launcher checkout's
current commit, not remote main). The default ref after merge is
`refs/remotes/origin/main`; the runner fetches origin before each run but
does not move the launcher branch. Keep the launcher script on a trusted
reviewed revision; update it deliberately when changing the automation.
An alternate schedule can be passed with `--cron "0 10 * * *"` at installation.
If reinstalling, disable the old sidecar and review/remove its config
yourself first.

Do not also enable the older Codex-initiated scheduled task. Interactive
on-demand Codex skill and major-checkpoint reviews remain available.

## What happens at each run

1. The launcher requires a clean Git checkout and takes an exclusive local
   schedule lock. It creates a new detached review worktree at the trusted
   source ref and keeps the active engineering checkout untouched.
2. Neon gets a separate detached audit worktree within that review worktree
   and actively implements evidence-backed changes. Each day it focuses on
   material tool/repository updates; Mondays broaden the audit to CAD context
   minimization, efficiency, maintainability and workflow design. It checks
   installed versions and available official documentation within permission
   limits, and reports when those checks are unavailable.
3. If the candidate is empty, no Astra process is started. Otherwise the
   runner launches Codex directly with model `gpt-6.3-astra` and the
   workspace-write sandbox, without waiting for a second schedule. Astra reads
   the review and patch as untrusted inputs, applies only justified changes
   to the review worktree, runs baseline and affected checks and uses Sol
   when the existing major-checkpoint rule requires it. It does not run
   Neon again.
4. The reviewed changes remain in the isolated review worktree. The runner
   exports `integrated.patch` if Astra finishes and the index/HEAD and
   whitespace checks pass. Read the Astra report and actual test logs:
   process completion is not proof of test success. Transfer accepted,
   verified changes through the normal reviewed Git workflow; do not merge
   or publish unattended. Failures and incomplete work are retained for
   inspection, not silently treated as success.

The sidecar is an app-managed scheduler for local CLI work; the full
Antigravity desktop app and machine should be running. It is not a native
shared model conversation. The sidecar appears under Automations, and the
headless AGY conversation may be accessible in Agent View; the raw JSON,
conversation ID and Markdown review are always saved on successful AGY
runs. No API keys or new global MCP grants are installed by this workflow.

## Handoff archive

The launcher keeps each run under ignored `build/neon-scheduled/<run>/`:

- `handoff.json`: source commit, status, model names and exact archive paths.
- `review-worktree/`: Astra's accepted local edits.
- Nested `build/neon-audits/<run>/`: raw AGY response, conversation ID,
  candidate.patch, Astra JSONL, stderr and final review.
- `integrated.patch`: Astra's resulting delta, not a blanket approval.

Do not overwrite or delete a pending audit. If a crash leaves
`running.lock`, check that no scheduled process is still running before
removing it. Review outputs before pruning worktrees with Git. No automatic
changes to source branches, staging, commits, pushes, global updates or
hardware operations are authorized.
