"""Exercise patch isolation without launching a real model or touching J65."""
from argparse import Namespace
import io
import json
import subprocess
import os
from pathlib import Path
import shutil
import threading
import unittest
from tests.git_fixture import AuditFixture, CONVERSATION
from unittest.mock import MagicMock, patch

from tools import neon_audit


class RemoteWorkspaceTests(AuditFixture):
    project = Path(__file__).resolve().parents[1]
    script = project / ".agents/skills/astra-harness-audit/scripts/worktree.sh"

    @classmethod
    def setUpClass(cls):
        git = shutil.which("git")
        if not git:
            raise unittest.SkipTest("Remote worktree helper needs Git")
        cls.bash = (Path(git).resolve().parent.parent / "bin/bash.exe"
                    if os.name == "nt" else Path("/bin/bash"))
        if not cls.bash.is_file():
            raise unittest.SkipTest("Remote worktree helper needs Bash")
        super().setUpClass()

    def setUp(self):
        super().setUp()
        self.attachment = self.root.parent / "persistent checkout"
        subprocess.run(["git", "clone", "-q", str(self.root), str(self.attachment)], check=True)
        self.base = self.attachment / "build/neon-reviews"
        self.sha = neon_audit.git(self.root, "rev-parse", "HEAD").decode().strip()

    def helper(self, *args, cwd=None, prefix=b""):
        return subprocess.run([self.bash, "-s", "--", *args], cwd=cwd or self.attachment,
                              input=prefix + self.script.read_bytes(), capture_output=True)

    def prepare(self, sha):
        result = self.helper(sha)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Pass the original POSIX path back to Bash even on Windows.
        path = result.stdout.decode().strip()
        return path, self.base / Path(path).name

    def test_isolate_pinned_revision_from_stale_checkout_and_previous_proposal(self):
        attachment = self.attachment
        git = neon_audit.git
        old = git(attachment, "rev-parse", "HEAD")
        (attachment / "code.py").write_text("user edits\n")
        (self.root / "code.py").write_text("published\n")
        git(self.root, "commit", "-qam", "new remote revision")
        sha = git(self.root, "rev-parse", "HEAD").decode().strip()

        for invalid in ("main", "0" * 40):
            self.assertNotEqual(self.helper(invalid).returncode, 0)
        for i in range(2):
            path, review = self.prepare(sha)
            self.assertEqual(git(review, "rev-parse", "HEAD").decode().strip(), sha)
            self.assertFalse(git(review, "branch", "--show-current").strip())
            self.assertFalse(git(review, "status", "--porcelain"))
            if i == 0:
                first = review
                (first / "code.py").write_text("proposal\n")
        self.assertNotEqual(first, review)
        self.assertNotEqual(self.helper(sha, cwd=review).returncode, 0)
        self.assertFalse((review / "build").exists())
        self.assertNotEqual(self.helper("--remove", sha, path + "/../" + review.name).returncode, 0)
        self.assertNotEqual(self.helper("--remove", sha[:12] + "0" * 28, path).returncode, 0)
        result = self.helper("--remove", sha, path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(review.exists())
        self.assertEqual((first / "code.py").read_text(), "proposal\n")
        self.assertEqual((attachment / "code.py").read_text(), "user edits\n")
        self.assertEqual(git(attachment, "rev-parse", "HEAD"), old)

    def test_preserve_ignored_evidence_and_inspect_proposals(self):
        path, review = self.prepare(self.sha)
        evidence = review / "build/rev-M/manifest.json"
        evidence.parent.mkdir(parents=True)
        evidence.write_text("record")
        self.assertFalse(neon_audit.git(review, "status", "--porcelain"))
        self.assertNotEqual(self.helper("--remove", self.sha, path).returncode, 0)
        self.assertEqual(evidence.read_text(), "record")
        (review / "new.py").write_text("new\n")
        (review / "code.py").write_text("proposal\n")
        neon_audit.git(review, "add", "code.py")
        result = self.helper("--inspect", self.sha, path)
        self.assertEqual(result.returncode, 0, result.stderr)
        for item in (b"!! build/rev-M/manifest.json", b"?? new.py", b"+proposal"):
            self.assertIn(item, result.stdout)
        self.assertNotEqual(self.helper("--remove", self.sha, path).returncode, 0)
        self.assertTrue((review / "new.py").is_file())

    def test_failed_add_releases_empty_reservation(self):
        stub = b'git() { if [[ " $* " == *" worktree add "* ]]; then return 1; fi; command git "$@"; }\n'
        result = self.helper(self.sha, prefix=stub)
        self.assertIn(b"Worktree setup failed", result.stderr)
        self.assertEqual(list(self.base.iterdir()), [])

    def test_cloud_setup_requires_explicit_supported_mode(self):
        setup = self.project / "tools/setup_graphite_cloud.sh"
        for args in ([], ["codex"], ["unknown"], ["antigravity", "extra"]):
            result = subprocess.run([self.bash, setup.as_posix(), *args], cwd=self.root,
                                    capture_output=True, env={**os.environ, "PATH": ""})
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(b"codex-native|antigravity", result.stderr)


class NeonAuditTests(AuditFixture):
    def setUp(self):
        # These fixtures simulate a separate agent process. An actual nested
        # audit must still be blocked, including when the suite runs in AGY.
        original_env = patch.object(os, "environ", os.environ.copy())
        original_env.start()
        self.addCleanup(original_env.stop)
        os.environ.pop("J65_NEON_AUDIT", None)
        super().setUp()
        self.repo = self.root
        self.args = Namespace(mode="change", focus="Test", minutes=1,
                              include_untracked=[], context_file=None)

    def git(self, *args):
        return neon_audit.git(self.repo, *args)

    def test_status_write_retries_a_transient_sharing_conflict(self):
        record = self.repo / "audit.json"
        record.write_text('{"status": "RUNNING"}', encoding="utf-8")
        replace = Path.replace
        attempts = 0

        def retry(pending, target):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                self.assertEqual(json.loads(target.read_bytes())["status"], "RUNNING")
                raise PermissionError("status reader has the file open")
            return replace(pending, target)

        with patch.object(Path, "replace", retry), patch.object(neon_audit.time, "sleep"):
            neon_audit.save_json(record, {"status": "SUCCESS"})
        self.assertEqual(attempts, 2)
        self.assertEqual(json.loads(record.read_bytes())["status"], "SUCCESS")
        self.assertFalse(record.with_suffix(".tmp").exists())

    def held_pipe(self, data=b""):
        # Keep a duplicate writer open as a surviving descendant would. The
        # watchdog releases it even if a regression waits indefinitely for EOF.
        read_fd, write_fd = os.pipe()
        writer = os.fdopen(write_fd, "wb", buffering=0)
        self.addCleanup(writer.close)
        writer.write(data)
        watchdog = threading.Timer(5, writer.close)
        watchdog.start()
        self.addCleanup(watchdog.cancel)
        self.pipe_writer = writer
        return os.fdopen(read_fd, "rb")

    def simulate(self, response, *, model=neon_audit.MODEL, code=0, cwd=None, minutes=0,
                 stream=io.BytesIO):
        def run(command, **kwargs):
            self.assertIn("--sandbox", command)
            self.assertNotIn("--dangerously-skip-permissions", command)
            self.assertIn("stream-json", command)
            self.assertEqual(command[command.index("--print-timeout") + 1],
                             f"{minutes}m" if minutes else "0")
            events = [
                {"event": "init", "init": dict(agent=neon_audit.AGENT, model=model,
                                                cwd=cwd or self.repo.as_posix(),
                                                permission_mode="request-review")},
                {"event": "step_update", "step_update": dict(step_type="tool", state="DONE",
                                                             tool_name="read_file", tool_info="private")},
                {"event": "result", "result": dict(status="ERROR" if code else "SUCCESS",
                                                   error="timeout" if code == 3 else "", response=response)},
            ]
            proc = MagicMock(returncode=code)
            proc.__enter__.return_value = proc
            proc.stdout = stream(b"".join((json.dumps(e) + "\n").encode() for e in events))
            return proc

        with patch.object(neon_audit.subprocess, "Popen", side_effect=run):
            return neon_audit.invoke_agent("fake", self.repo, "review", minutes, self.repo)

    def test_cli_result_and_runtime(self):
        result = self.simulate("review")
        self.assertEqual(result["runtime"]["tools"], {"read_file": 1})
        self.assertNotIn("private", (self.repo / "agy.json").read_text())
        self.assertNotIn("private", (self.repo / "progress.json").read_text())
        self.simulate("review", minutes=35)
        with self.assertRaisesRegex(RuntimeError, "nonempty review"):
            self.simulate("  ")
        with self.assertRaisesRegex(RuntimeError, "Unverified"):
            self.simulate("review", model="wrong")
        with self.assertRaisesRegex(RuntimeError, "detached working directory"):
            self.simulate("review", cwd=self.repo.parent.as_posix())
        with self.assertRaisesRegex(RuntimeError, "timeout"):
            self.simulate("", code=3)
        with self.assertRaisesRegex(RuntimeError, "0x40010004.*logoff"):
            self.simulate("", code=0x40010004)
        with self.assertRaisesRegex(RuntimeError, "0x40010004.*logoff"):
            self.simulate("", code=0x40010004, stream=lambda _: io.BytesIO(b'{"event":'))

    @patch.object(neon_audit, "DRAIN_SECONDS", 0.25)
    def test_exit_with_inherited_stdout(self):
        result = self.simulate("review", stream=self.held_pipe)
        self.assertFalse(self.pipe_writer.closed)
        self.assertEqual(result["response"], "review")

    def receipt(self, worktree, prompt):
        brief = worktree / "build/neon-context.md"
        self.assertIn(brief.as_posix(), prompt)
        text = brief.read_text(encoding="utf-8")
        self.assertIn(self.args.focus, text)
        self.assertIn("Git HEAD: ", text)
        self.assertIn("Tracked files: ", text)
        self.assertNotIn("omitted.py", text)
        self.assertIn("Do not run Git", prompt)
        receipt = text.splitlines()[0].removeprefix("Completion line: ")
        self.assertNotIn(receipt, prompt)
        return "fixture review\n" + receipt

    def test_background_snapshot_and_status(self):
        # Capture only the detached launch. Snapshot and export use real Git.
        original = subprocess.Popen
        received = []
        def launch(command, **kwargs):
            if command[-1] != "--worker":
                return original(command, **kwargs)
            worker = MagicMock()
            worker.stdin.write.side_effect = lambda payload: received.append(json.loads(payload))
            return worker

        self.args.minutes = 0
        with patch.object(neon_audit.subprocess, "Popen", side_effect=launch):
            archive = neon_audit.run_audit(self.repo, self.args, "fake", background=True)
        self.assertEqual(len(received), 1)
        self.assertNotIn("minute limit", received[0][2])
        (self.repo / "code.py").write_text("later edit\n")
        self.assertFalse((archive / "candidate.patch").exists())
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(neon_audit.status(self.repo, "latest"), 0)
            self.assertIn("RUNNING", output.getvalue())
        def complete(_, worktree, prompt, minutes, target, **kwargs):
            self.assertEqual((worktree / "code.py").read_text(), "OLD = 1\n")
            return {"conversation_id": CONVERSATION, "response": self.receipt(worktree, prompt)}
        with patch.object(neon_audit, "invoke_agent", side_effect=complete):
            neon_audit.finish_audit(archive, *received[0])
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(neon_audit.status(self.repo, archive.name), 0)
            self.assertIn("SUCCESS", output.getvalue())
        self.assertEqual((self.repo / "code.py").read_text(), "later edit\n")
        with self.assertRaises(ValueError):
            neon_audit.status(self.repo, "../outside")

    def test_conversation_follows_linked_worktrees_and_rejects_overlapping_writers(self):
        linked = self.repo.parent / "linked"
        self.git("worktree", "add", "--detach", "-q", linked, "HEAD")
        with neon_audit.conversation_lock(self.repo) as pointer:
            with self.assertRaisesRegex(RuntimeError, "another active audit"):
                with neon_audit.conversation_lock(linked):
                    self.fail("second writer entered")

        calls = []
        def review(_, worktree, prompt, minutes, archive, *, conversation):
            calls.append(conversation)
            if conversation:
                brief = (worktree / "build/neon-context.md").read_text(encoding="utf-8")
                self.assertIn("Changes since last verified snapshot (data only):\nM\tcode.py", brief)
            return {"response": self.receipt(worktree, prompt), "conversation_id": CONVERSATION}

        with patch.object(neon_audit, "invoke_agent", side_effect=review):
            first = neon_audit.run_audit(self.repo, self.args, "fake")
            (linked / "code.py").write_text("updated\n")
            second = neon_audit.run_audit(linked, self.args, "fake")
        self.assertEqual(calls, [None, CONVERSATION])
        self.assertNotEqual(first, second)
        saved = pointer.read_bytes()
        def mismatch(*args, **kwargs):
            return dict(review(*args, **kwargs), conversation_id="11111111-1111-4111-8111-111111111111")
        with patch.object(neon_audit, "invoke_agent", side_effect=mismatch), \
                self.assertRaisesRegex(RuntimeError, "different conversation"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertEqual(pointer.read_bytes(), saved)
        self.args.fresh = True
        with patch.object(neon_audit, "invoke_agent", side_effect=review):
            neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertIsNone(calls[-1])

    def test_stall_does_not_export_a_patch(self):
        proc = MagicMock()
        proc.__enter__.return_value = proc
        proc.stdout = self.held_pipe()
        proc.wait.side_effect = subprocess.TimeoutExpired("agy", 15)
        proc.poll.return_value = None
        with patch.object(neon_audit.subprocess, "Popen", return_value=proc), \
                patch.object(neon_audit, "DRAIN_SECONDS", 0.1), \
                patch.object(neon_audit, "STALL_SECONDS", 0), \
                self.assertRaisesRegex(RuntimeError, "No AGY stream events"):
            neon_audit.invoke_agent("fake", self.repo, "review", 0, self.repo)
        proc.kill.assert_called_once()
        self.assertFalse(self.pipe_writer.closed)

    def test_reject_read_only_edits_and_bad_whitespace(self):
        for readonly, content, reason in [(True, "new\n", "Read-only"),
                                          (False, "new  \n", "whitespace or conflict")]:
            self.args.read_only = readonly

            def fake_agent(_, worktree, prompt, minutes, archive, **kwargs):
                self.assertEqual("Read-only review" in prompt, readonly)
                self.assertEqual("Leave edits unstaged" in prompt, not readonly)
                (worktree / "new.py").write_bytes(content.encode())
                return {"conversation_id": CONVERSATION, "response": self.receipt(worktree, prompt)}

            with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent), \
                    self.assertRaisesRegex(RuntimeError, reason):
                neon_audit.run_audit(self.repo, self.args, "fake")
            self.assertFalse(list((self.repo / "build").rglob("candidate.patch")))

    def test_soft_denial_cannot_export_a_patch(self):
        refused = {"status": "SUCCESS", "response": "Error: read_file denied"}
        with patch.object(neon_audit, "invoke_agent", return_value=refused), \
                self.assertRaisesRegex(RuntimeError, "workspace receipt"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        archive = next((self.repo / "build/neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())
        self.assertEqual((archive / "review.md").read_text(), refused["response"])

    def test_only_neon_delta_is_exported(self):
        (self.repo / "code.py").write_text("PARENT = 2\n", encoding="utf-8")
        self.git("add", "code.py")
        (self.repo / "code.py").write_text("PARENT = 3\n", encoding="utf-8")
        (self.repo / "included.py").write_text("PARENT_NEW = 4\n", encoding="utf-8")
        (self.repo / "omitted.py").write_text("not sent\n", encoding="utf-8")
        self.args.include_untracked = ["included.py"]
        before = self.git("status", "--porcelain=v1", "-z")

        def fake_agent(_, worktree, prompt, minutes, archive, **kwargs):
            self.assertEqual((worktree / "code.py").read_text(), "PARENT = 3\n")
            self.assertEqual((worktree / "included.py").read_text(), "PARENT_NEW = 4\n")
            self.assertFalse((worktree / "omitted.py").exists())
            (worktree / "code.py").write_text("PARENT = 3\nNEON = 5\n", encoding="utf-8")
            (worktree / "new.py").write_text("NEON_NEW = 6\n", encoding="utf-8")
            return {"status": "SUCCESS", "response": self.receipt(worktree, prompt), "conversation_id": CONVERSATION}

        with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent):
            archive = neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertEqual(self.git("status", "--porcelain=v1", "-z"), before)
        self.assertEqual((self.repo / "code.py").read_text(), "PARENT = 3\n")
        self.assertFalse((self.repo / "new.py").exists())
        result = json.loads((archive / "audit.json").read_text())
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["changed_files"], ["code.py", "new.py"])
        self.assertEqual(result["omitted_untracked_count"], 1)
        delta = (archive / "candidate.patch").read_text()
        self.assertIn("+NEON = 5", delta)
        self.assertNotIn("OLD = 1", delta)
        self.assertNotIn("included.py", delta)
        self.git("apply", "--check", archive / "candidate.patch")
        self.git("apply", archive / "candidate.patch")
        self.assertEqual((self.repo / "code.py").read_text(), "PARENT = 3\nNEON = 5\n")
        self.assertTrue((self.repo / "new.py").is_file())

    def test_focused_audit_can_follow_dependencies_across_the_snapshot(self):
        self.args.focus = "Check code.py"
        dependency = "library/helper.py"
        (self.repo / "library").mkdir()
        (self.repo / dependency).write_text("original\n")
        self.git("add", dependency)
        self.git("commit", "-qm", "Shared dependency")
        for i in range(65):
            (self.repo / f"source-{i:02}.py").write_text("new\n")
        self.git("add", ".")

        def review(_, worktree, prompt, minutes, archive, **kwargs):
            self.assertIn("full tracked repository", prompt)
            self.assertNotIn("at most one", prompt)
            brief = (worktree / "build/neon-context.md").read_text(encoding="utf-8")
            self.assertIn("source-64.py", brief)
            self.assertEqual((worktree / dependency).read_text(), "original\n")
            for path in ("code.py", dependency):
                (worktree / path).write_text("fixed\n")
            return {"conversation_id": CONVERSATION, "response": self.receipt(worktree, prompt)}

        with patch.object(neon_audit, "invoke_agent", side_effect=review):
            archive = neon_audit.run_audit(self.repo, self.args, "fake")
        record = json.loads((archive / "audit.json").read_bytes())
        self.assertEqual(record["changed_files"], ["code.py", dependency])
        self.assertEqual((self.repo / dependency).read_text(), "original\n")

    def test_staged_neon_edit_blocks_candidate_patch(self):
        def fake_agent(_, worktree, prompt, minutes, archive, **kwargs):
            (worktree / "code.py").write_text("unexpected\n", encoding="utf-8")
            neon_audit.git(worktree, "add", "code.py")
            return {"status": "SUCCESS", "response": self.receipt(worktree, prompt)}

        with patch.object(neon_audit, "invoke_agent", side_effect=fake_agent), \
                self.assertRaisesRegex(RuntimeError, "snapshot index"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        self.assertEqual((self.repo / "code.py").read_text(), "OLD = 1\n")
        archive = next((self.repo / "build" / "neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())
        self.assertEqual(json.loads((archive / "audit.json").read_text())["status"], "ERROR")

    def test_failed_agent_does_not_export(self):
        with patch.object(neon_audit, "invoke_agent", side_effect=RuntimeError("failed")), \
                self.assertRaisesRegex(RuntimeError, "failed"):
            neon_audit.run_audit(self.repo, self.args, "fake")
        archive = next((self.repo / "build" / "neon-audits").iterdir())
        self.assertFalse((archive / "candidate.patch").exists())

    def test_interrupted_agent_records_error_without_export(self):
        with patch.object(neon_audit, "invoke_agent", side_effect=KeyboardInterrupt), \
                self.assertRaises(KeyboardInterrupt):
            neon_audit.run_audit(self.repo, self.args, "fake")
        archive = next((self.repo / "build" / "neon-audits").iterdir())
        record = json.loads((archive / "audit.json").read_bytes())
        self.assertEqual(record["status"], "ERROR")
        self.assertEqual(record["error"], "Audit interrupted")
        self.assertIn("finished", record)
        self.assertFalse((archive / "candidate.patch").exists())

    def test_recursion_guard_blocks_real_nested_invocation(self):
        with patch.object(os, "environ", {"J65_NEON_AUDIT": "1"}), \
                self.assertRaisesRegex(RuntimeError, "Do not invoke an audit"):
            neon_audit.run_audit(self.repo, self.args, "fake")


if __name__ == "__main__":
    unittest.main()
