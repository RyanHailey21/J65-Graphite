"""Fail-closed patch boundary for the unprivileged cloud maintenance lanes."""
import argparse
from pathlib import Path, PurePosixPath
import os
import subprocess
import tempfile


MAX_PATCH = 1_000_000
MAX_FILES = 40
PROTECTED = {
    "check.py", "tools/revision.py", "tools/validate.py", "tools/parts.py",
    "tools/rebuild.py", "tools/build_storage.py", "tools/print_status.py", "tools/printed_arm.py",
    "tools/arm_lab.py", "tools/arm_spares.py", "tools/package_print.py", "tools/arc.py",
    ".gitignore", ".gitattributes", ".gitmodules",
}
PROTECTED_PREFIXES = (
    "tools/neon_", "tools/graphite_cloud_", "tools/setup_graphite_cloud",
    "tests/test_neon_", "tests/test_graphite_cloud_",
    ".agents/skills/astra-harness-audit/", ".agents/skills/graphite-cloud-audit/",
    ".agents/agents/astra-harness-auditor.md",
    ".agents/agents/graphite-cloud", "docs/cloud-maintenance",
)
TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".csv", ".toml", ".yaml", ".yml"}


def allowed_path(path):
    """Only low-risk text representations, docs, skills and offline tooling."""
    p = PurePosixPath(path)
    if (not path or p.is_absolute() or ".." in p.parts or "\\" in path
            or any(ord(ch) < 32 or ord(ch) == 127 for ch in path)):
        return False
    # Reject case aliases on Windows and ambiguous names, auth/log/caches.
    lower = path.lower()
    if (any(part.lower() in {".git", ".env", "build", "__pycache__"}
            for part in p.parts) or any(part.startswith(".") for part in p.parts[1:])):
        return False
    if lower in {x.lower() for x in PROTECTED} or lower.startswith(PROTECTED_PREFIXES):
        return False
    if lower in {"readme.md", "agents.md"}:
        return path in {"README.md", "AGENTS.md"}
    if p.suffix.lower() not in TEXT_SUFFIXES:
        return False
    # All native CAD, firmware, release evidence, workflows and configuration
    # outside these namespaces require a separately authorized manual PR.
    return path.startswith(("docs/", "tools/", "tests/", ".agents/skills/",
                            ".codex/agents/"))


def git(root, env, *args):
    proc = subprocess.run(["git", "-C", str(root), "-c", "core.hooksPath=/dev/null", *args],
                          capture_output=True, env=env, check=False)
    if proc.returncode:
        raise ValueError(proc.stderr.decode("utf-8", "replace").strip() or "Git check failed")
    return proc.stdout


def validate_patch(root, patch, expected_count=None):
    """Apply only to a temporary index; never materialize or execute candidate code."""
    root, patch = Path(root).resolve(), Path(patch).resolve()
    size = patch.stat().st_size
    if not 0 < size <= MAX_PATCH:
        raise ValueError("Patch is empty or exceeds the maintenance size limit")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, env, "read-tree", "HEAD")
        git(root, env, "apply", "--cached", "--check", "--whitespace=error", str(patch))
        git(root, env, "apply", "--cached", "--whitespace=error", str(patch))
        raw = git(root, env, "diff", "--cached", "--raw", "--no-renames", "-z").split(b"\0")
        records = raw[:-1]
        if len(records) % 2:
            raise ValueError("Unexpected Git change records")
        paths = []
        for header, name in zip(records[::2], records[1::2]):
            fields = header.split()
            if len(fields) != 5:
                raise ValueError("Unexpected Git change header")
            old_mode, new_mode, _, _, status = fields
            path = name.decode("utf-8", "strict")
            if not allowed_path(path):
                raise ValueError(f"Manual review required for protected/unrecognized path: {path!r}")
            if (old_mode not in {b":000000", b":100644", b":100755"}
                    or new_mode not in {b"000000", b"100644", b"100755"}
                    or status not in {b"A", b"D", b"M"}
                    or (status == b"M" and old_mode[1:] != new_mode)
                    or (status == b"A" and new_mode != b"100644")):
                raise ValueError(f"Non-regular file or executable/mode change: {path!r}")
            paths.append(path)
        if not 0 < len(paths) <= MAX_FILES:
            raise ValueError("No changes or too many changed files")
        if expected_count is not None and len(paths) != expected_count:
            raise ValueError("Patch and PR file counts differ; check for truncation or renames")
        for record in git(root, env, "diff", "--cached", "--numstat", "--no-renames", "-z").split(b"\0"):
            if record and record.split(b"\t", 2)[0] == b"-":
                raise ValueError("Binary changes require manual review")
        git(root, env, "diff", "--cached", "--check")
        return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patch", type=Path)
    parser.add_argument("--expected-count", type=int)
    args = parser.parse_args()
    try:
        paths = validate_patch(Path.cwd(), args.patch, args.expected_count)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Cloud handoff blocked: {exc}\n")
    print(f"Patch gate passed: {len(paths)} text files")


if __name__ == "__main__":
    main()
