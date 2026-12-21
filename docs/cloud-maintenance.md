# J65-Graphite Cloud maintenance

Use this lane from any computer. GitHub is the durable cross-provider
handoff; neither a Codex Cloud task nor an Antigravity Remote Agents
conversation inherits the Windows desktop's native tools or local files.
The existing interactive Codex audit and desktop sidecar remain alternative
local workflows. Do not enable competing recurring schedules.

## Native subscription lane (preferred, experimental CLI dispatch)

No Dot, API key or Windows machine is required for the native Antigravity
producer and manual Codex Cloud integration. Direct unattended CLI dispatch
is experimental until the account-specific auth/model/permissions smoke tests
below succeed. Leave the API workflow repository variable
`NEON_CLOUD_HANDOFF_ENABLED` unset/false; do not enable both lanes.

### Configure the two native projects

1. At https://chatgpt.com/codex/ create a private `J65-Graphite Cloud`
   environment attached to this repo and `main`. Use the setup command
   `bash tools/setup_graphite_cloud.sh codex-cad` and publish it after the
   CAD smoke checks below pass. It installs the pinned Python project
   dependencies into a user-local Python 3.12 virtual environment and
   the latest stable official SolidCraft CLI for Linux. For offline-only
   review, use `codex-native` instead. Neither mode installs AGY or changes auth.
   Enable native automatic PR review in Codex's code review settings.
2. At https://antigravity.google.com/ open/create the remote project and
   attach this repo. Connect GitHub as the repository owner; use Request
   Review/sandbox. In **Project Settings > Environment**, set the ordinary
   non-secret variable `GRAPHITE_CODEX_NATIVE_CLI=1`. Set
   `GRAPHITE_CODEX_CLOUD_ENV` to the actual private published Codex Cloud
   environment ID (not the display name; use the environment settings/CLI
   selector, never guess it). Leave `GRAPHITE_CODEX_DIRECT_ENABLED` unset.
   The committed environment setup conditionally installs the official
   `@openai/codex@0.175.0` CLI under the remote user's home. This version
   introduced `codex exec --cloud`; review new versions before upgrading.
   The script requires Node/npm and access to the official registry. If an
   already installed newer compatible CLI is used, the wrapper checks its
   actual `exec --help` options (including --env or --cloud-env).
3. In the native Codex Cloud environment, turn on Agent internet access and
   select **All (unrestricted)**. Use the normal project tools and configured
   MCP connections on both providers. Codex Cloud fetches public PR metadata
   and immutable diffs from `api.github.com` without credentials. Antigravity
   needs the npm registry and ChatGPT endpoints for the optional CLI dispatch.
   Network access does not change account or connector permissions. See
   [Codex Cloud internet access](https://learn.chatgpt.com/docs/cloud/internet-access).

### Headless SolidCraft

The CAD lane resolves the latest stable release from the official
[Tangency Labs releases](https://github.com/tangency-labs/solidcraft/releases),
verifies the exact Linux CLI archive against the release asset SHA-256,
and records the installed version and checksum outside the repository.
It does not use a Python wrapper as the CLI. Existing Rev M evidence records
the historical engineering tool version; new releases must pass native
checks before being relied on. Allow HTTPS to `api.github.com`,
`github.com` and the official release CDN `release-assets.githubusercontent.com`
during setup and in CAD tasks that refresh the CLI. Allow PyPI package
hosts during setup. No model API keys are needed.

Configure the published environment start skill to run the following before
each CAD task (not during an in-progress design change). The version check
fails closed if the latest release cannot be verified; do not silently use
an older build. Ensure the paths are available in subsequent command
shells through the environment configuration or use the explicit export.

```bash
export PATH="$HOME/.local/share/graphite-python/bin:$HOME/.local/bin:$PATH"
python3 tools/graphite_cloud_solidcraft.py
solidcraft-cli --version
solidcraft-cli skill
python3 check.py -q
python3 tools/parts.py
python3 tools/arc.py --review
```

Run the full native checks at initial environment qualification and after
each SolidCraft upgrade; reuse their observed results for subsequent tasks
on the same version and commit. For the non-destructive preview, inspect
`solidcraft-cli snapshot --help` first:

```bash
mkdir -p build/cloud-review
solidcraft-cli snapshot --in cad/ARC.sc --out build/cloud-review/ARC.png --width 1600 --height 1200 --no-grid --no-axes
```

Keep the preview and staged assembly under ignored `build/`, and verify
that the sealed CAD and release files remain unchanged. If the renderer or
native checks fail, report the exact blocker; offline CI is not a native
CAD validation. Do not publish an environment as CAD-ready if they fail.
A previously published filesystem does not automatically advance to the
latest CLI without the start-skill refresh or an environment update.

### Authentication persistence experiment (no API key)

**Do not run this in an agent prompt or capture a login transcript.** The
user performs the device-code sign-in in a remote conversation's interactive
Terminal; the code is secret. Enable device code login in ChatGPT Settings >
Security if required. Confirm both services are signed in to the right
personal accounts. In conversation A, open the J65 repository terminal:

```bash
export PATH="$HOME/.local/share/graphite-codex/node_modules/.bin:$PATH"
codex --version
python3 tools/graphite_cloud_codex.py status
# Only if status reports no saved ChatGPT login:
codex login --device-auth
# Complete the displayed device authorization only at the official OpenAI site.
python3 tools/graphite_cloud_codex.py status
python3 tools/graphite_cloud_codex.py smoke
```

Record only the nonsecret status, thread ID, and whether the expected reply
was received. In Codex web, verify the task used the intended environment,
requested model `gpt-6.3-astra`, and appropriate permissions from the actual
UI. The requested model is not proof it was served. Do not print, copy,
read or migrate `auth.json`, OAuth/access/refresh tokens, or login logs into
AGY, GitHub, environment variables, or persistent Gemini settings.

In the **same project**, start a completely new remote conversation B (do
not resume A). Allow normal environment setup to finish; do **not** log in
again or copy credentials. In its terminal, run:

```bash
python3 tools/graphite_cloud_codex.py status
python3 tools/graphite_cloud_codex.py smoke
```

The status check only examines the official CLI's login mode and supported
flags; a real smoke run additionally verifies the authenticated cloud
request. If either fails, the fresh-conversation login is not established,
so keep direct dispatch disabled. Repeat after the scheduled-run boundary
and a typical idle interval; a one-time success is not proof of indefinite
refresh. Google documents fresh environments for new conversations. The
supported sign-in cache must remain private to the intended runtime.
Do not attempt to persist it in `.gemini`, repository files, uploaded files,
project environment variables, or network secrets. A nonsecret probe alone
is not proof of subscription billing or of the model. Consult the actual
Codex account UI to confirm allowance usage and model.

### Dispatch a real proposal

Only after the above passes, enable `GRAPHITE_CODEX_DIRECT_ENABLED=1` in the
remote project's ordinary environment variables. Run the `graphite-cloud-audit`
skill manually before enabling an automation. For an owner-authored
`neon-audit/` draft eligible for the bounded text-patch gate, pass its PR
number and exact head SHA:

```bash
python3 tools/graphite_cloud_codex.py dispatch --pr 123 --head FULL_40_CHARACTER_SHA
```

The numerals above are examples; substitute the actual values. The wrapper
checks live GitHub metadata, owner, same-repository branches, draft state and
bounds, and submits only a fixed instruction plus trusted IDs to Codex Cloud
using the official CLI. The Cloud task rechecks the pinned base/head and
validates the downloaded patch on the trusted main checkout without executing
candidate code. Use native Codex PR review or an Astra Cloud task for broader
drafts, including native CAD, CI, agent routing or handoff policy. An owner can
request `@codex review` on a draft if automatic review has not started.
Start an Astra Cloud review on the trusted base and validate candidate changes
in a separate workspace. Apply the normal Sol, CI and engineering checks before
integration. If a CLI result
is uncertain, look for the original task before opening another. The paid
GitHub Action remains a separately configured alternative.

To pause, unset `GRAPHITE_CODEX_DIRECT_ENABLED` and pause the AGY schedule.
If the live login persistence experiment fails, native auto-review plus a
manual Astra Cloud task remains the supported keyless workflow. No accounts,
keys, authorizations, live model behavior or schedules are provisioned by this
repository alone. See [Codex authentication](https://learn.chatgpt.com/docs/auth),
[CLI cloud support](https://github.com/openai/codex/pull/65586) and
[Antigravity Remote Agents](https://antigravity.google/docs/remote-agents/).

---

## 1. Optional API-based Codex Cloud (interactive Astra)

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

## 2. Optional API-billed GitHub handoff (alternative only)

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

## 3. Antigravity Remote Agents producer (both lanes)

At https://antigravity.google.com/ create a **remote** project named
`J65-Graphite`, attach the GitHub repo, connect the GitHub plugin as the owner,
and confirm `.agents/environment.json` runs the offline check. Connect the
needed plugins and MCP tools in the remote project. The auditor uses default
tools, workspace MCP and customizations that the runtime exposes. Desktop-only
MCP servers and plugins need their own remote setup. Run `graphite-cloud-audit`
manually on `main`. Choose Gemini 4 Neon Extra or Extra High when exposed and
verify the model and effort from the actual run. See
[Antigravity custom agents](https://antigravity.google/docs/subagents/) and
[Remote Agents](https://antigravity.google/docs/remote-agents/).

The manual audit should create a `neon-audit/…` draft only if it finds a
justified change. Verify the actor, model, source diff and checks. Use native
Astra review for broad changes and the verified CLI handoff for eligible
drafts. Follow the repository revision process for CAD proposals.

Then use Antigravity's `/automation` or Automations tab to save a daily 9 AM
local-time remote automation, with a fresh conversation per run. Suggested
prompt after the manual producer check passes:

> Use the repository's graphite-cloud-audit skill in the J65-Graphite remote
> project. Implement and verify evidence-backed fixes with the normal tools.
> Run focused daily audits and a broader Monday pass. Publish one draft on a
> new neon-audit/ branch when the audit produces a justified change. Link the
> PR for native Astra review and report the checks and remaining limits.

The schedule and conversation history live in Antigravity Remote Agents.
Use provider sign-in and keep credentials out of project files and audit logs.

## 4. Paid GitHub Action boundary and engineering checks

- The trusted base workflow treats the proposal patch as data and checks
  its exact source SHA, file count, size, paths and modes using an isolated
  Git index. No Neon branch code is checked out in API-key-bearing or
  write-token jobs. The maintenance lane accepts text docs, offline helper
  tools, skills and tests. All native CAD, authoritative CAD inputs, firmware,
  release evidence, workflow/handoff controls, binary files and suspicious
  paths use the native review route rather than this automated gate.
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
