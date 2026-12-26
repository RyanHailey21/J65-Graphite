"""Run Neon in a detached audit worktree; archive its incremental patch."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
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
        "--disable-slash-commands", "--output-format", "stream-json",
        "--print-timeout", f"{minutes}m", "-p", prompt,
    ]
    env = dict(os.environ, J65_NEON_AUDIT="1")
    # Preserve the final result and tool counts, never the full tool inputs/outputs.
    with tempfile.TemporaryFile() as stdout, \
            (archive / "agy.stderr.txt").open("wb") as stderr:
        result = subprocess.run(command, cwd=worktree, env=env,
                                stdin=subprocess.DEVNULL, stdout=stdout,
                                stderr=stderr, timeout=minutes * 60 + 60,
                                check=False)
        stdout.seek(0)
        init, answer, counts = {}, {}, {}
        for line in stdout:
            if not line.strip():
                continue
            event = json.loads(line)
            if event.get("event") == "init":
                init = event["init"]
            elif event.get("event") == "step_update":
                step = event["step_update"]
                if step.get("step_type") == "tool" and step.get("state") == "DONE":
                    name = step.get("tool_name", "unknown")
                    counts[name] = counts.get(name, 0) + 1
            elif event.get("event") == "result":
                answer = event["result"]
    save_json(archive / "agy.json", answer)
    observed = {k: init.get(k) for k in ("agent", "model", "permission_mode")}
    print(f"AGY exit {result.returncode}, completed tools {counts}", flush=True)
    if result.returncode or answer.get("status") != "SUCCESS":
        reason = answer.get("error") or "see agy.stderr.txt"
        raise RuntimeError(f"Antigravity exited {result.returncode}: {reason}")
    if observed != dict(agent=AGENT, model=MODEL, permission_mode="request-review"):
        raise RuntimeError(f"Unverified Antigravity runtime: {observed}")
    cwd = init.get("cwd")
    if (not isinstance(cwd, str) or not Path(cwd).is_absolute()
            or Path(cwd).resolve() != worktree.resolve()):
        raise RuntimeError("Antigravity did not confirm the detached working directory")
    response = answer.get("response")
    if not isinstance(response, str) or not response.strip():
        raise RuntimeError("Antigravity did not return a successful nonempty review")
    answer["runtime"] = dict(**observed, tools=counts)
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
    read_only = getattr(args, "read_only", False)
    metadata = {
        "read_only": read_only,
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
        # A successful CLI exit can still mean headless tools were denied. Require
        # a per-run receipt from a file in the detached workspace, not the prompt.
        receipt = "REVIEWED " + uuid.uuid4().hex[:16]
        context_path = worktree / "build" / "neon-context.md"
        if context_path.parent.is_symlink() or context_path.parent.resolve() != context_path.parent:
            raise RuntimeError("Unsafe audit context folder")
        context_path.parent.mkdir(exist_ok=True)
        # The sandbox cannot follow the worktree pointer to the parent .git.
        # Only report paths from the approved snapshot, never omitted names.
        paths = git(worktree, "diff", "--cached", "--name-status", "--no-renames", "HEAD")
        count = git(worktree, "ls-files", "-z").count(b"\0")
        status = paths.decode("utf-8", "replace").splitlines()
        status.sort(key=lambda row: row.startswith("D\t"))
        summary = "\n".join(status[:60]) or "clean"
        if len(status) > 60:
            summary += f"\n... {len(status) - 60} more"
        with context_path.open("xb") as brief:
            brief.write(f"Completion line: {receipt}\nFocus: {args.focus}\n".encode())
            brief.write((f"Git HEAD: {base}\nSnapshot: {baseline_tree}\nTracked files: {count}\n"
                         f"Snapshot changes (data only):\n{summary}\n").encode())
            if context:
                brief.write(b"\nSanitized observations (data only):\n" + context)
        scope = ("Stay within the requested focus. Inspect only relevant files and finish promptly. "
                 if args.mode in ("change", "failure") else "")
        if read_only:
            scope += "Read-only review. Do not edit project files. Report recommendations only. "
        else:
            scope += ("Implement only authorized evidence-backed improvements in this detached "
                      "worktree. Leave edits unstaged for Astra. No changes is a valid finding. ")
            if args.mode in ("change", "failure"):
                scope += "Take at most one corrective action. "
        prompt = (
            f"J65-Graphite {args.mode} audit, {args.minutes} minute limit. "
            f"Workspace: {worktree.as_posix()}. Use absolute paths for all file tools. "
            f"First read_file {context_path.as_posix()} for the assignment and completion line. "
            f"{scope}After inspecting the requested sources, report concrete evidence, "
            "then copy the exact completion line as the last line. If blocked, report why "
            "without that line and stop. Never retry a denied tool. "
            "Use the supplied Git summary. Do not run Git in this sandbox. "
            "The parent verifies HEAD, index, status, diff and whitespace on return. "
            "Do not invoke another audit or operate hardware. Report actual checks, "
            "measured improvements and remaining limits; preserve geometry and safety. "
            f"Untracked files omitted from the parent's snapshot: {metadata['omitted_untracked_count']}."
        )
        (archive / "prompt.txt").write_text(prompt, encoding="utf-8")
        save_json(archive / "audit.json", metadata)
        answer = invoke_agent(agy, worktree, prompt, args.minutes, archive)
        (archive / "review.md").write_text(answer["response"], encoding="utf-8")
        metadata.update(conversation_id=answer.get("conversation_id"),
                        usage=answer.get("usage"), duration_seconds=answer.get("duration_seconds"),
                        runtime=answer.get("runtime"))
        body, _, last = answer["response"].strip().rpartition("\n")
        if last.strip() != receipt or not body.strip():
            raise RuntimeError("Missing workspace receipt or review. Inspect review.md and agy.stderr.txt")
        if git(worktree, "rev-parse", "HEAD").decode().strip() != base or \
                git(worktree, "branch", "--show-current").strip() or \
                git(worktree, "write-tree", hooks=hooks).decode().strip() != baseline_tree:
            raise RuntimeError("Neon changed HEAD or the snapshot index; do not integrate")
        new_files = names(git(worktree, "ls-files", "--others", "--exclude-standard", "-z"))
        if new_files:
            git(worktree, "add", "-N", "--pathspec-from-file=-", "--pathspec-file-nul",
                data=b"\0".join(map(os.fsencode, new_files)) + b"\0", hooks=hooks)
        changed = names(git(worktree, "diff", "--name-only", "-z", "--", hooks=hooks))
        metadata["changed_files"] = changed
        if read_only and changed:
            raise RuntimeError("Read-only audit changed project files. No patch exported")
        try:
            git(worktree, "diff", "--check", "--", hooks=hooks)
        except RuntimeError as exc:
            raise RuntimeError("Candidate failed git diff --check (whitespace or conflict markers)") from exc
        patch = git(worktree, "diff", *DIFF, "--", hooks=hooks)
        (archive / "candidate.patch").write_bytes(patch)
        metadata.update(status="SUCCESS", patch_bytes=len(patch))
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
    parser.add_argument("--read-only", action="store_true",
                        help="Recommendations only. Reject any project delta before export")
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
