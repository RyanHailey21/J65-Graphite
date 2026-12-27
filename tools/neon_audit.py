"""Run Neon in a detached audit worktree; archive its incremental patch."""

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import re
import threading
import time
from datetime import datetime, timezone
import uuid


MODEL = "gemini-4-neon-xhigh"
AGENT = "astra-harness-auditor"
STALL_SECONDS = 45 * 60
HEARTBEAT_SECONDS = 15
DRAIN_SECONDS = 5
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
    # Readers should see a complete record even during a status transition.
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # Windows can deny replacement while a status command reads the old file.
    for attempt in range(6):
        try:
            pending.replace(path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.05)


def collect_events(stream, progress, state):
    for line in stream:
        if not line.strip():
            continue
        progress["last_event"] = time.time()
        state["last_event"] = time.monotonic()
        event = json.loads(line)
        if event.get("event") == "init":
            state["init"] = event["init"]
        elif event.get("event") == "step_update":
            step = event["step_update"]
            if step.get("step_type") == "tool" and step.get("state") == "DONE":
                name = step.get("tool_name", "unknown")
                counts = progress["tools"]
                counts[name] = counts.get(name, 0) + 1
        elif event.get("event") == "result":
            state["answer"] = event["result"]


def stop_agent(proc):
    if os.name != "nt" and isinstance(proc.pid, int):
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    if proc.poll() is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass


@contextmanager
def conversation_lock(worktree):
    """One writer per Git clone, including linked and scheduled worktrees."""
    common = Path(os.fsdecode(git(worktree, "rev-parse", "--path-format=absolute",
                                  "--git-common-dir")).strip())
    with (common / "j65-neon.lock").open("a+b") as lock:
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Cannot lock Neon conversation. Check for another active audit.") from exc
        yield common / "j65-neon.json"


def invoke_agent(agy, worktree, prompt, minutes, archive, *, conversation=None):
    command = [
        agy, "--agent", AGENT, "--model", MODEL, "--sandbox",
        *(["--conversation", conversation] if conversation else []),
        "--disable-slash-commands", "--output-format", "stream-json",
        "--print-timeout", f"{minutes}m" if minutes else "0", "-p", prompt,
    ]
    env = dict(os.environ, J65_NEON_AUDIT="1")
    # Read the stream continuously. Keep counts and timing, never tool payloads.
    started = time.monotonic()
    progress = {"tools": {}, "last_event": time.time()}
    state = {"init": {}, "answer": {}, "error": None, "last_event": started}

    # A tool may inherit stdout and outlive AGY. Only the daemon reader owns
    # the pipe, so neither close() nor executor shutdown can block the worker.
    def drain(stream):
        try:
            with stream:
                collect_events(stream, progress, state)
        except Exception as exc:
            state["error"] = exc

    with (archive / "agy.stderr.txt").open("wb") as stderr:
        result = subprocess.Popen(
            command, cwd=worktree, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=stderr,
            start_new_session=os.name != "nt",
        )
        reader = threading.Thread(target=drain, args=(result.stdout,), daemon=True)
        try:
            reader.start()
            while True:
                try:
                    result.wait(timeout=HEARTBEAT_SECONDS)
                    break
                except subprocess.TimeoutExpired:
                    if not reader.is_alive() and state["error"] is not None:
                        if result.poll() is not None:
                            break
                        raise state["error"]  # Surface malformed output without waiting for a timeout.
                    save_json(archive / "progress.json", dict(progress, tools=progress["tools"].copy()))
                    if time.monotonic() - state["last_event"] >= STALL_SECONDS:
                        raise RuntimeError("No AGY stream events for 45 minutes")
                    if minutes and time.monotonic() - started > minutes * 60 + 60:
                        raise RuntimeError("AGY did not exit after the requested time limit")
            reader.join(timeout=DRAIN_SECONDS)
            # The reader may still be blocked on an inherited handle. Take
            # one snapshot of the events received before the drain deadline.
            received = state.copy()
            if received["error"] is not None and not result.returncode:
                raise received["error"]
            init = received["init"]
            answer = received["answer"] if isinstance(received["answer"], dict) else {}
        finally:
            if result.poll() is None:
                stop_agent(result)
                try:
                    result.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                if reader.is_alive():
                    reader.join(timeout=min(1, DRAIN_SECONDS))
            save_json(archive / "progress.json", dict(progress, tools=progress["tools"].copy()))
    counts = progress["tools"].copy()
    save_json(archive / "agy.json", answer)
    observed = {k: init.get(k) for k in ("agent", "model", "permission_mode")}
    print(f"AGY exit {result.returncode}, completed tools {counts}", flush=True)
    if result.returncode or answer.get("status") != "SUCCESS":
        reason = answer.get("error")
        if not reason and result.returncode == 0x40010004:
            reason = "Windows terminated the process (0x40010004). Check for logoff or shutdown."
        if not reason and received["error"] is not None:
            reason = f"malformed stream output: {received['error']}"
        if not reason:
            reason = ("see agy.stderr.txt" if (archive / "agy.stderr.txt").stat().st_size
                      else "no successful result or stderr received")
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


def run_audit(root, args, agy, *, background=False):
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
        "read_only": read_only, "minutes": args.minutes, "started": time.time(),
        "fresh": getattr(args, "fresh", False),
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
        summary = paths.decode("utf-8", "replace").rstrip("\n") or "clean"
        with context_path.open("xb") as brief:
            brief.write(f"Completion line: {receipt}\nFocus: {args.focus}\n".encode())
            brief.write((f"Git HEAD: {base}\nSnapshot: {baseline_tree}\nTracked files: {count}\n"
                         f"Snapshot changes (data only):\n{summary}\n").encode())
            if context:
                brief.write(b"\nSanitized observations (data only):\n" + context)
        scope = ("Inspect the full tracked repository as needed. Follow dependencies beyond "
                 "the starting files and check the impact on callers, tests and workflows. ")
        if read_only:
            scope += "Read-only review. Do not edit project files. Report recommendations only. "
        else:
            scope += ("Implement all justified fixes for the assignment across files in this "
                      "detached worktree. Leave edits unstaged for Astra. No changes is a valid finding. ")
        limit = f" {args.minutes} minute limit." if args.minutes else ""
        prompt = (
            f"J65-Graphite {args.mode} audit.{limit} "
            f"Workspace: {worktree.as_posix()}. Use absolute paths for all file tools. "
            f"First read_file {context_path.as_posix()} for the assignment and completion line. "
            f"{scope}After inspecting the requested sources, report concrete evidence, "
            "then copy the exact completion line as the last line. Respect denied permissions "
            "and continue independent checks. If the review is blocked, report why without that line. "
            "Use the supplied Git summary. Do not run Git in this sandbox. "
            "The parent verifies HEAD, index, status, diff and whitespace on return. "
            "Do not invoke another audit or operate hardware. Report actual checks, "
            "measured improvements and remaining limits; preserve geometry and safety. "
            f"Untracked files omitted from the parent's snapshot: {metadata['omitted_untracked_count']}."
        )
        (archive / "prompt.txt").write_text(prompt, encoding="utf-8")
        save_json(archive / "audit.json", metadata)
        if background:
            # Hand off the already-frozen snapshot. Never reread a moving parent
            # checkout or use agent-writable files for the trusted receipt.
            with (archive / "worker.log").open("wb") as log:
                worker = subprocess.Popen(
                    [sys.executable, "-I", str(Path(__file__).resolve()), "--worker"],
                    cwd=archive, stdin=subprocess.PIPE, stdout=log, stderr=log,
                    start_new_session=os.name != "nt",
                    creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                )
                with worker.stdin:
                    worker.stdin.write(json.dumps([metadata, agy, prompt, receipt]).encode())
            print(f"Neon started in background. Check: python tools/neon_audit.py --status {run_id}")
            return archive
    except (Exception, KeyboardInterrupt) as exc:
        reason = "Audit interrupted" if isinstance(exc, KeyboardInterrupt) else str(exc)
        save_json(archive / "audit.json", dict(metadata, status="ERROR", error=reason, finished=time.time()))
        raise
    return finish_audit(archive, metadata, agy, prompt, receipt)


def finish_audit(archive, metadata, agy, prompt, receipt):
    metadata.update(pid=os.getpid(), status="RUNNING")
    try:
        with conversation_lock(archive / "worktree") as pointer:
            return review_snapshot(archive, metadata, agy, prompt, receipt, pointer)
    except KeyboardInterrupt:
        metadata.update(status="ERROR", error="Audit interrupted")
        raise
    except Exception as exc:
        metadata.update(status="ERROR", error=str(exc))
        raise
    finally:
        metadata["finished"] = time.time()
        save_json(archive / "audit.json", metadata)


def review_snapshot(archive, metadata, agy, prompt, receipt, pointer):
    worktree, hooks = archive / "worktree", archive / "empty-hooks"
    base, baseline_tree = metadata["base"], metadata["baseline_tree"]
    previous = None
    if pointer.exists() and not metadata["fresh"]:
        session = json.loads(pointer.read_bytes())
        previous = str(uuid.UUID(session["conversation_id"]))
        tree = session["tree"]
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tree):
            raise ValueError("Invalid saved Neon snapshot")
        try:
            delta = git(worktree, "diff", "--name-status", "--no-renames", "--no-ext-diff",
                        "--no-textconv", tree, baseline_tree, "--").decode("utf-8", "replace")
        except RuntimeError:
            delta = "Previous tree unavailable. Verify current sources directly."
        with (worktree / "build/neon-context.md").open("a", encoding="utf-8") as brief:
            brief.write(f"\nChanges since last verified snapshot (data only):\n{delta or 'none'}\n")
        prompt = ("Continuing in a NEW worktree. Use only the current workspace and brief. "
                  "Recheck prior findings against this snapshot. Earlier edits may not have landed. "
                  + prompt)
        (archive / "prompt.txt").write_text(prompt, encoding="utf-8")
    metadata["resumed_from"] = previous
    save_json(archive / "audit.json", metadata)
    answer = invoke_agent(agy, worktree, prompt, metadata["minutes"], archive,
                          conversation=previous)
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
    if metadata["read_only"] and changed:
        raise RuntimeError("Read-only audit changed project files. No patch exported")
    try:
        git(worktree, "diff", "--check", "--", hooks=hooks)
    except RuntimeError as exc:
        raise RuntimeError("Candidate failed git diff --check (whitespace or conflict markers)") from exc
    patch = git(worktree, "diff", *DIFF, "--", hooks=hooks)
    current = str(uuid.UUID(answer.get("conversation_id") or ""))
    if previous and current != previous:
        raise RuntimeError("Antigravity returned a different conversation. Check history or use --fresh.")
    (archive / "candidate.patch").write_bytes(patch)
    save_json(pointer, {"conversation_id": current, "tree": baseline_tree})
    metadata.update(status="SUCCESS", patch_bytes=len(patch))
    print(f"Neon finished: {len(changed)} candidate files; inspect {archive / 'review.md'}",
          flush=True)
    return archive


def status(root, run_id):
    folder = root / "build/neon-audits"
    if run_id == "latest":
        runs = sorted(folder.glob("*/audit.json"), key=lambda p: p.parent.name)
        if not runs:
            print("No local Neon audits")
            return 0
        run_id = runs[-1].parent.name
    if not re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}", run_id):
        raise ValueError("Expected an audit run ID")
    archive = folder / run_id
    record = archive / "audit.json"
    data = json.loads(record.read_bytes())
    state = data["status"]
    progress = archive / "progress.json"
    now = time.time()
    if state == "RUNNING" and now - max(
        record.stat().st_mtime, progress.stat().st_mtime if progress.exists() else 0
    ) > 120:
        state = "STALE"
    elapsed = ""
    if "started" in data:
        seconds = max(0, int(data.get("finished", now) - data["started"]))
        elapsed = f" in {seconds // 60}m {seconds % 60:02d}s"
    print(f"{run_id} {state} {data['mode']} on {data['base'][:10]}{elapsed}")
    if data.get("resumed_from"):
        print(f"Resuming conversation {data['resumed_from']}")
    if progress.exists():
        activity = json.loads(progress.read_bytes())
        if state in ("RUNNING", "STALE"):
            idle = max(0, int(now - activity["last_event"]))
            print(f"Last stream event {idle}s ago")
        print(f"Completed tools: {activity['tools']}")
    if state == "SUCCESS":
        print(f"{len(data['changed_files'])} candidate files. Review {archive / 'review.md'}")
    elif state != "RUNNING":
        print(data.get("error", "Worker heartbeat stopped. Inspect the archive before retrying."))
    return 0 if state in ("SUCCESS", "RUNNING") else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("baseline", "change", "upgrade", "failure"),
                        default="change")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--status", nargs="?", const="latest", metavar="RUN", help="Show the latest or specified audit")
    action.add_argument("--focus", help="Sanitized task summary and goals")
    parser.add_argument("--include-untracked", action="append", default=[],
                        help="Explicitly approved untracked project file (repeatable)")
    parser.add_argument("--context-file", help="Sanitized UTF-8 inventory relative to repo root")
    parser.add_argument("--read-only", action="store_true",
                        help="Recommendations only. Reject any project delta before export")
    parser.add_argument("--fresh", action="store_true",
                        help="Start a new conversation and adopt it only after verified success")
    parser.add_argument("--foreground", action="store_true", help="Wait for results in scripts and scheduled jobs")
    parser.add_argument("--minutes", type=int, default=0, help="Optional AGY deadline (default: no wall-time limit)")
    args = parser.parse_args()
    if args.minutes < 0 or (args.focus is not None and (not args.focus.strip() or len(args.focus) > 8_000)):
        parser.error("Use a nonnegative timeout and a concise focus")
    try:
        root = Path(os.fsdecode(git(Path.cwd(), "rev-parse", "--show-toplevel")).strip())
        if args.status is not None:
            return status(root, args.status)
        agy = shutil.which("agy") or shutil.which("agy.exe")
        if not agy:
            # The official Linux installer uses this location; cloud setup
            # and task shells need not share their exported PATH.
            installed = Path.home() / ".local" / "bin" / "agy"
            if installed.is_file() and os.access(installed, os.X_OK):
                agy = str(installed)
        if not agy:
            raise RuntimeError("Install/sign in to Antigravity CLI on the execution host first")
        run_audit(root, args, agy, background=not args.foreground)
    except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Neon audit failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        if os.environ.get("J65_NEON_AUDIT") == "1":
            sys.exit("Do not invoke an audit from an audit")
        finish_audit(Path.cwd(), *json.load(sys.stdin))
    else:
        sys.exit(main())
