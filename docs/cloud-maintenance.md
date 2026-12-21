# J65-Graphite Cloud maintenance

Use this lane from any computer. GitHub is the durable cross-provider
handoff; neither a Codex Cloud task nor an Antigravity Remote Agents
conversation inherits the Windows desktop's native tools or local files.
The existing interactive Codex audit and desktop sidecar remain alternative
local workflows. Do not enable competing recurring schedules.

## 1. Codex Cloud (interactive Astra)

Connect `RyanHailey21/J65-Graphite` to Codex. In ChatGPT/Codex, choose
Work in > Cloud > Create environment, select the repository, name the
private environment `J65-Graphite Cloud`, and use this installation command
from the repository root:

```bash
bash tools/setup_graphite_cloud.sh codex
```

The script checks Python/Git and recorded CAD, installs the official Linux
AGY CLI when needed, and selects the Gemini API provider without storing a
key. Review the installer and its actual download destinations. Keep internet
access restricted: allow the official installer/downloader hosts during
setup; allow the Gemini API HTTPS host `generativelanguage.googleapis.com`
and `developers.openai.com` for the docs MCP as needed. Grant additional
exact tool domains only after verifying their purpose. Configure the
current Codex Cloud environment's HTTP/network secret `GEMINI_API_KEY`
for the Gemini API host (prefer the personal vault for private values).
Create the key in Google AI Studio with appropriate model access and usage
limits. Do not paste it into chat, source, shell history, the setup script,
or a legacy setup-only secret. A direct environment variable exposes its
value to task processes; do not use that as a silent fallback if the proxy
substitution fails. Gemini API billing is separate from plan quotas.

Publish the environment after preparing it and test a new task on the
integration branch before merging to main:

```bash
export PATH="$HOME/.local/bin:$PATH"
agy --version
agy --model gemini-4-neon-xhigh --sandbox --output-format json --print-timeout 2m -p "Reply CLOUD_OK; do not use tools or edit files."
python3 check.py -q
python3 -m unittest discover -s tests -p 'test_neon*.py' -v
python3 -m unittest discover -s tests -p 'test_graphite_cloud*.py' -v
```

If the exact model, API authentication, network proxy, sandbox, or agent
profile fails, report the blocker instead of bypassing it. Use
`$astra-harness-audit` in a regular cloud Astra chat and ask it to integrate
the candidate and rerun checks. Do not launch the desktop sidecar or nested
Codex process in the cloud task. Cloud workspaces are per-task; open a
reviewable PR to transfer accepted work and preserve useful reports rather
than relying on an ignored local build folder across providers.

## 2. Enable the GitHub handoff (after reviewing and merging this setup)

The trusted base-branch workflow `.github/workflows/astra-neon-handoff.yml`
is **disabled by default**. It accepts only the repository owner's new or
updated same-repository `neon-audit/` PRs targeting `main`. Do not weaken the
actor/fork check; if Antigravity authenticates as a service account instead
of the owner, stop and explicitly verify that account before adapting it.

In GitHub Settings for this repository:

1. Enable Actions if necessary. In Environments create `astra-neon-handoff`.
   Restrict deployment branches to **selected branches, main only**. Do not
   permit PR head branches or tags. Add `OPENAI_API_KEY` as an **environment
   secret** (not a repository-wide secret), using a dedicated OpenAI API
   project key with usage limits and Astra access. If your GitHub plan
   cannot enforce this environment restriction, keep the workflow disabled.
   Unattended operation requires no environment approval barrier; use one
   while smoke-testing if desired, but the job will then wait for approval.
2. In Actions > General, allow GitHub Actions to create pull requests if
   you want the verified draft publication stage. Do not grant blanket
   repository write permissions; the workflow grants only its final job
   the scoped write permissions. Keep normal main branch protections.
3. In Actions > Variables set repository variable
   `NEON_CLOUD_HANDOFF_ENABLED` to `true` only when ready. No variable means
   no billable Astra run. To pause, set it to `false` and pause the remote
   schedule; cancel any in-progress workflows separately.

If using the GitHub CLI after configuring the protected environment:

```bash
gh secret set OPENAI_API_KEY --env astra-neon-handoff --repo RyanHailey21/J65-Graphite
gh variable set NEON_CLOUD_HANDOFF_ENABLED --body true --repo RyanHailey21/J65-Graphite
```

The official Codex GitHub Action invokes `gpt-6.3-astra` through the OpenAI
API; it does not consume a signed-in Codex Cloud chat or guarantee the review
appears in ChatGPT's task list. API billing is separate. Reports live in the
GitHub Actions artifact, and accepted changes are accessible on GitHub.

## 3. Antigravity Remote Agents producer

At https://antigravity.google.com/ create a **remote** project named
`J65-Graphite`, attach the GitHub repo, connect the GitHub plugin as the owner,
and confirm the repository setup in `.agents/environment.json` runs the
offline check. Configure remote permissions to request review/sandbox, not
Turbo. Create a fresh remote conversation on main and run the
`graphite-cloud-audit` skill manually. Choose Gemini 4 Neon Extra if the
model picker supports it; verify the model in the actual run. A generic
Pro automation tier may not guarantee exact Neon/effort; if the automation
UI cannot select or demonstrate the requested model, do not claim it does.

The manual smoke run should create a small, meaningful, policy-compliant
draft proposal on `neon-audit/…` and finish the Astra workflow. Verify the
actor, exact model, accepted diff, report, offline test job and output draft
PR. Do not invent a pointless repository change just to trigger the test.

Then use Antigravity's `/automation` or Automations tab to save a daily 9 AM
local-time remote automation, with a fresh conversation per run. Suggested
prompt (keep the schedule paused until smoke test and permissions pass):

> Use the repository's graphite-cloud-audit skill in the J65-Graphite remote
> project. Follow the auditor profile, run focused daily update audits and a
> broader Monday audit, actively implement evidence-backed low-risk fixes,
> and publish one bounded draft PR on a new neon-audit/ branch targeting main
> only when the patch gate and offline checks pass. Skip no-op or duplicate
> audits. Never merge or modify main, use hardware, alter permissions, install
> global tools, or change sealed CAD/firmware. Link the PR and list limitations.

Approve only the permissions necessary for the GitHub branch/PR operation,
repository commands and approved docs lookups. Do not add broad personal
tokens or copy the Windows configuration. The schedule and conversation
history live in Antigravity Remote Agents, not the desktop sidecar.

## 4. Handoff guarantees and limits

- The trusted base workflow treats the proposal patch as data and checks
  its exact source SHA, file count, size, paths and modes using an isolated
  Git index. No Neon branch code is checked out in API-key-bearing or
  write-token jobs. The maintenance lane accepts text docs, offline helper
  tools, skills and tests. All native CAD, authoritative CAD inputs, firmware,
  release evidence, workflow/handoff controls, binary files and suspicious
  paths require a separate human-reviewed route. This is intentional.
- Astra uses a read-only repository token and the official action's API
  proxy, workspace-write sandbox and drop-sudo protection to make local
  edits on the trusted base. It must not execute candidate code. A separate
  fresh job validates Astra's exact patch and runs `check.py -q` in a
  network-disabled, unprivileged container with no API or write credentials.
  The publish job checks the same patch and stale head/base, applies it as
  data, then commits/pushes only to a new `astra-integrated/` branch and opens
  a separate **draft** PR. No merge, release or automatic approval.
- `reject`, `needs_manual`, failed checks, unavailable required Sol review,
  stale base/head, blocked paths and empty patches stop publication. Review
  artifacts are retained for 30 days by Actions when available. If the source
  PR changes, a new event supersedes an older run. Output PRs do not retrigger
  the producer lane. GitHub may require a human to approve ordinary CI for
  workflow-created draft PRs; the independent offline job already ran, but
  never bypass standard checks or branch protection.
- `check.py -q` verifies committed recorded CAD evidence and tests. It does
  not prove native geometry equivalence, live motion, interference, FEA,
  slicing, physical performance or hardware safety. Use the Windows/native
  engineering workflow when required. Local MCP endpoints and hardware are
  not magically reachable from either cloud provider.
- The setup and GitHub workflow are repository-side configuration. Creating
  the private Codex environment, API keys, environment restrictions, enabling
  the opt-in, connecting the remote GitHub account and enabling its schedule
  are account-side actions. Test actual services after configuration. The
  local fixtures do not exercise provider billing, real model sessions or
  the hosted Actions runner.
