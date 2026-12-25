"""Run Neon in a detached audit worktree; archive its incremental patch."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone
import uuid


MODEL = "gemini-4-neon-xhigh"
AGENT = "astra-harness-auditor"
DIFF = ("--binary", "--full-index", "--no-ext-diff", "--no-textconv")


def git(repo, *args, data=None, hooks=None):
    command = ["git", "--literal-pathspecs"]
    if hooks is not None:
        command += ["-c", f"core.hooksPath={hooks}"]
    result = subprocess.run(
        [*command, "-C", str(repo), *map(str, args)],
        input=data, capture_output=True, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip()
                           or f"Git failed: {args[0]}")
    return result.stdout


def names(data):
    return [os.fsdecode(item) for item in data.split(b"\0") if item]


def safe_file(root, relative):
    path = root / relative
    if Path(relative).is_absolute() or not path.resolve().is_relative_to(root):
        raise RuntimeError(f"File is outside the checkout: {relative}")
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"Expected a regular file: {relative}")
    return path


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def invoke_agent(agy, worktree, prompt, minutes, archive):
    command = [
        agy, "--agent", AGENT, "--model", MODEL, "--sandbox",
        "--disable-slash-commands", "--output-format", "json",
        "--print-timeout", f"{minutes}m", "-p", prompt,
    ]
    env = dict(os.environ, J65_NEON_AUDIT="1")
    with (archive / "agy.json").open("wb") as stdout, \
            (archive / "agy.stderr.txt").open("wb") as stderr:
        result = subprocess.run(command, cwd=worktree, env=env,
                                stdin=subprocess.DEVNULL, stdout=stdout,
                                stderr=stderr, timeout=minutes * 60 + 60,
                                check=False)
    if result.returncode:
        raise RuntimeError(f"Antigravity exited {result.returncode}; see archive")
    answer = json.loads((archive / "agy.json").read_text(encoding="utf-8-sig"))
    if answer.get("status") != "SUCCESS" or not isinstance(answer.get("response"), str):
        raise RuntimeError("Antigravity did not return a successful review")
    return answer


def run_audit(root, args, agy):
    """Never apply the candidate patch to the caller's checkout."""
    if os.environ.get("J65_NEON_AUDIT") == "1":
        raise RuntimeError("Do not invoke an audit from an audit")
    root = root.resolve()
    base = git(root, "rev-parse", "HEAD").decode().strip()
    if git(root, "ls-files", "-u"):
        raise RuntimeError("Resolve the parent checkout's merge conflicts first")
    tracked = git(root, "diff", *DIFF, "HEAD", "--")
    untracked = set(names(git(root, "ls-files", "--others", "--exclude-standard", "-z")))
    included = sorted(set(args.include_untracked))
    for path in included:
        if path not in untracked:
            raise RuntimeError(f"Not an untracked, non-ignored file: {path}")
        safe_file(root, path)
    context = None
    if args.context_file:
        context = safe_file(root, args.context_file).read_bytes()
        if len(context) > 200_000:
            raise RuntimeError("Use a smaller sanitized runtime inventory")
        context.decode("utf-8")

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid.uuid4().hex[:8]
    archive = root / "build" / "neon-audits" / run_id
    archive.mkdir(parents=True)
    worktree = archive / "worktree"
    hooks = archive / "empty-hooks"
    hooks.mkdir()
    metadata = {
        "status": "RUNNING", "base": base, "agent": AGENT, "model": MODEL,
        "mode": args.mode, "focus": args.focus, "worktree": str(worktree),
        "included_untracked": included,
        "omitted_untracked_count": len(untracked - set(included)),
    }
    save_json(archive / "audit.json", metadata)
    print(f"Neon audit archive: {archive}", flush=True)

    try:
        if git(root, "rev-parse", "HEAD").decode().strip() != base:
            raise RuntimeError("Parent HEAD changed while preparing the snapshot")
        git(root, "worktree", "add", "--detach", "--quiet", worktree, base, hooks=hooks)
        if tracked:
            git(worktree, "apply", "--index", "--binary", "--whitespace=nowarn",
                "-", data=tracked, hooks=hooks)
        for relative in included:
            source = safe_file(root, relative)
            target = worktree / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            git(worktree, "add", "--", relative, hooks=hooks)
        if git(root, "diff", *DIFF, "HEAD", "--") != tracked:
            raise RuntimeError("Parent tracked changes moved while preparing the snapshot")
        baseline_tree = git(worktree, "write-tree", hooks=hooks).decode().strip()
        metadata["baseline_tree"] = baseline_tree
        if not (worktree / ".agents" / "agents" / f"{AGENT}.md").is_file():
            raise RuntimeError("The isolated checkout has no auditor agent definition")
        context_note = ""
        if context is not None:
            context_path = worktree / "build" / "neon-context.md"
            context_path.parent.mkdir(parents=True, exist_ok=True)
            context_path.write_bytes(context)
            context_note = " Read build/neon-context.md for sanitized runtime context."
        prompt = (
            f"J65-Graphite {args.mode} audit. Focus: {args.focus}.\n"
            "Actively implement evidence-backed improvements within this detached "
            "audit worktree, following the auditor profile. Its index is the "
            "parent's input snapshot and may contain staged parent edits. Preserve "
            "that index and HEAD: do not git add, commit, switch, reset or push. "
            "Leave all your own changes unstaged for Astra to review and integrate. "
            "Do not invoke another audit or operate hardware. Report actual checks, "
            "measured improvements and remaining limits. For native CAD proposals, "
            "use staged copies and follow AGENTS.md's revision and validation process. "
            f"Untracked files omitted from the parent's snapshot: {metadata['omitted_untracked_count']}."
            + context_note
        )
        (archive / "prompt.txt").write_text(prompt, encoding="utf-8")
        save_json(archive / "audit.json", metadata)
        answer = invoke_agent(agy, worktree, prompt, args.minutes, archive)
        (archive / "review.md").write_text(answer["response"], encoding="utf-8")
        metadata.update(conversation_id=answer.get("conversation_id"),
                        usage=answer.get("usage"), duration_seconds=answer.get("duration_seconds"))
        if git(worktree, "rev-parse", "HEAD").decode().strip() != base or \
                git(worktree, "branch", "--show-current").strip() or \
                git(worktree, "write-tree", hooks=hooks).decode().strip() != baseline_tree:
            raise RuntimeError("Neon changed HEAD or the snapshot index; do not integrate")
        new_files = names(git(worktree, "ls-files", "--others", "--exclude-standard", "-z"))
        if new_files:
            git(worktree, "add", "-N", "--pathspec-from-file=-", "--pathspec-file-nul",
                data=b"\0".join(map(os.fsencode, new_files)) + b"\0", hooks=hooks)
        patch = git(worktree, "diff", *DIFF, "--", hooks=hooks)
        changed = names(git(worktree, "diff", "--name-only", "-z", "--", hooks=hooks))
        (archive / "candidate.patch").write_bytes(patch)
        metadata.update(status="SUCCESS", changed_files=changed, patch_bytes=len(patch))
        print(f"Neon finished: {len(changed)} candidate files; inspect {archive / 'review.md'}",
              flush=True)
        return archive
    except Exception as exc:
        metadata.update(status="ERROR", error=str(exc))
        raise
    finally:
        save_json(archive / "audit.json", metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("baseline", "change", "upgrade", "failure"),
                        default="change")
    parser.add_argument("--focus", required=True, help="Sanitized task summary and goals")
    parser.add_argument("--include-untracked", action="append", default=[],
                        help="Explicitly approved untracked project file (repeatable)")
    parser.add_argument("--context-file", help="Sanitized UTF-8 inventory relative to repo root")
    parser.add_argument("--minutes", type=int, default=30, help="AGY review timeout")
    args = parser.parse_args()
    if args.minutes < 1 or len(args.focus) > 8_000:
        parser.error("Use a positive timeout and a concise focus")
    try:
        agy = shutil.which("agy") or shutil.which("agy.exe")
        if not agy:
            # The official Linux installer uses this location; cloud setup
            # and task shells need not share their exported PATH.
            installed = Path.home() / ".local" / "bin" / "agy"
            if installed.is_file() and os.access(installed, os.X_OK):
                agy = str(installed)
        if not agy:
            raise RuntimeError("Install/sign in to Antigravity CLI on the execution host first")
        root = Path(os.fsdecode(git(Path.cwd(), "rev-parse", "--show-toplevel")).strip())
        run_audit(root, args, agy)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Neon audit failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
