"""Manage disposable build storage. The CLI previews superseded CAD stages."""

import argparse
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
MARK = ".j65-preview.sha256"


def regular(path):
    flags = path.lstat()
    if (
        stat.S_ISLNK(flags.st_mode)
        or getattr(flags, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError(f"Linked path: {path}")
    if not (stat.S_ISREG(flags.st_mode) or stat.S_ISDIR(flags.st_mode)):
        raise ValueError(f"Unexpected file type: {path}")


def platformio():
    pio = shutil.which("pio") or shutil.which("platformio")
    if not pio:
        local = Path.home() / ".platformio/penv"
        binary = local / ("Scripts/pio.exe" if os.name == "nt" else "bin/pio")
        if binary.is_file():
            pio = str(binary)
    if not pio:
        raise SystemExit("Install PlatformIO Core to compile the controller.")
    return pio


def controller_build(root, *, isolated=False):
    """Compile in a private workspace and publish only the last completed log."""
    pio = platformio()
    build = root / "build"
    build.mkdir(exist_ok=True)
    regular(build)
    if build.resolve() != build:
        raise ValueError(f"Unexpected build path: {build}")
    with tempfile.TemporaryDirectory(prefix="pio-", dir=build) as tmp:
        stage = Path(tmp)
        env = os.environ.copy()
        env["PLATFORMIO_WORKSPACE_DIR"] = str(stage / "work")
        for key in ("BUILD", "LIBDEPS", "BUILD_CACHE"):
            env.pop(f"PLATFORMIO_{key}_DIR", None)
        if isolated:
            env["PLATFORMIO_CORE_DIR"] = str(stage / "core")
            for key in ("PLATFORMS", "PACKAGES", "CACHE", "GLOBALLIB"):
                env.pop(f"PLATFORMIO_{key}_DIR", None)

        log = stage / "compile.log"
        cmd = [pio, "run", "-d", str(root / "Controller"),
               "-e", "stage1", "-e", "stage2", "-e", "stage3", "-e", "stage4", "-e", "stage5", "-e", "j65"]
        with log.open("x", encoding="utf-8") as output, subprocess.Popen(
            cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
        ) as process:
            try:
                for line in process.stdout:
                    output.write(line)
                    print(line, end="", flush=True)
                status = process.wait()
            except BaseException:
                # Terminal Ctrl+C also reaches the compiler. Let it release open
                # files before removing the workspace, particularly on Windows.
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise
        log.replace(build / "controller.log")
        return status


def check_stage(root, stage):
    rev = stage.parent
    if rev == root / "build/arc-07/planetary":
        regular(root / "build")
        valid = re.fullmatch(r"hardware(?:-\d{4})?", stage.name)
    else:
        valid = (
            rev.parent == root / "build"
            and re.fullmatch(r"rev-[A-Z]+", rev.name)
            and re.fullmatch(r"(preview|cad|fit|release)-\d{3,4}", stage.name)
        )
    if not valid:
        raise ValueError(f"Unexpected build location: {stage}")
    for part in [rev.parent, rev, stage]:
        regular(part)
    if stage.resolve() != stage:
        raise ValueError(f"Unexpected resolved location: {stage}")


def digest(stream):
    with stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def snapshot(stage, *, live_model=None):
    """The marker never supplies paths. Enumerate the actual tree without following links."""
    h = hashlib.sha256()
    entries = []
    pending = [stage]
    while pending:
        for p in sorted(pending.pop().iterdir()):
            regular(p)
            if p == stage / MARK or (
                live_model and p == live_model.with_name(f".~{live_model.name}.lock")
            ):
                continue
            if p.name.startswith(".") or p.name.endswith((".lock", ".bak")):
                raise ValueError(f"Protected entry: {p}")
            entries.append(p)
            h.update(p.relative_to(stage).as_posix().encode() + b"\0")
            if p.is_dir():
                pending.append(p)
            else:
                h.update(digest(p.open("rb")).encode())
    return h.hexdigest(), entries


def prune_stage(root, stage, *, apply=False):
    """Retire only a verified, unchanged, untracked generated preview."""
    check_stage(root, stage)
    if stage.name.startswith("release-"):
        raise ValueError("Cannot remove a release")
    marker = stage / MARK
    regular(marker)
    stamp, entries = snapshot(stage)
    if marker.read_text(encoding="ascii") != stamp:
        return 0
    if subprocess.check_output(
        ["git", "ls-files", "--", stage.relative_to(root)], cwd=root
    ):
        return 0
    size = sum(p.stat().st_size for p in entries if p.is_file())
    if apply:
        check_stage(root, stage)
        live_stamp, entries = snapshot(stage)
        regular(marker)
        if live_stamp != stamp or marker.read_text(encoding="ascii") != stamp:
            return 0
        for p in reversed(entries):
            regular(p)
            if p.resolve() != p:
                raise ValueError(f"Unexpected resolved location: {p}")
            if p.is_dir():
                p.rmdir()
            else:
                p.unlink()
        marker.unlink()
        stage.rmdir()
    print("Removed" if apply else "Would remove", stage, f"({size / 1e6:.1f} MB)")
    return size


def prune(root, *, apply=False):
    """Keep two completed stages per revision and mode. Never prune releases."""
    build = root / "build"
    if not build.exists():
        return 0
    regular(build)
    total = 0
    for rev in sorted(build.glob("rev-*")):
        if not re.fullmatch(r"rev-[A-Z]+", rev.name):
            continue
        regular(rev)
        if not rev.is_dir():
            continue
        groups = {"cad": [], "preview": [], "fit": []}
        for stage in rev.iterdir():
            match = re.fullmatch(r"(preview|cad|fit)-(\d{3,4})", stage.name)
            if not match:
                continue
            try:
                check_stage(root, stage)
                marker = stage / MARK
                if marker.is_file():
                    regular(marker)
                    if marker.stat().st_size != 64 or not re.fullmatch(
                        "[0-9a-f]{64}", marker.read_text(encoding="ascii")
                    ):
                        continue
                    groups[match[1]].append(
                        (marker.stat().st_mtime_ns, int(match[2]), stage)
                    )
            except (OSError, ValueError) as exc:
                print(f"Skipped {stage}: {exc}")
        for group in groups.values():
            for _, _, stage in sorted(group)[:-2]:
                try:
                    total += prune_stage(root, stage, apply=apply)
                except (OSError, ValueError) as exc:
                    print(f"Skipped {stage}: {exc}")
    return total


def completed_preview(root, stage):
    if stage.name.startswith("release-"):
        raise ValueError("A release cannot be marked for pruning")
    try:
        check_stage(root, stage)
        stamp, _ = snapshot(stage)
        with (stage / MARK).open("x", encoding="ascii") as f:
            f.write(stamp)
        prune(root, apply=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Automatic cleanup skipped: {exc}")


def pack_analysis(root, stage, names):
    """Preserve analysis toolpaths byte-for-byte. Only called for the new release."""
    check_stage(root, stage)
    if not stage.name.startswith("release-"):
        raise ValueError("Expected a release")
    folder = stage / "slice"
    regular(folder)
    paths = sorted(folder.iterdir())
    if not names or {p.name for p in paths} != set(names):
        raise ValueError("Missing or unexpected analysis slices")
    archive = stage / "analysis.zip"
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        candidate = Path(tmp) / archive.name
        with ZipFile(candidate, "x", compression=ZIP_DEFLATED, compresslevel=1) as z:
            for path in paths:
                regular(path)
                if path.suffix != ".gcode" or not path.is_file():
                    raise ValueError(f"Unexpected analysis file: {path}")
                z.write(path, path.relative_to(stage).as_posix())
        with ZipFile(candidate) as z:
            hashes = {}
            for path in paths:
                regular(folder)
                regular(path)
                hashes[path] = digest(z.open(path.relative_to(stage).as_posix()))
                if digest(path.open("rb")) != hashes[path]:
                    raise ValueError(f"Changed analysis path: {path}")
        # Windows rename refuses an existing target and works without permission
        # to create hard links. POSIX rename could overwrite the previous ZIP.
        if os.name == "nt":
            candidate.rename(archive)
        else:
            os.link(candidate, archive)
        for path in paths:
            check_stage(root, stage)
            regular(folder)
            regular(path)
            if digest(path.open("rb")) != hashes[path]:
                raise ValueError(f"Changed analysis path: {path}")
            path.unlink()
    folder.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply", action="store_true", help="Remove unchanged older previews now"
    )
    args = parser.parse_args()
    amount = prune(ROOT, apply=args.apply)
    print("Removed" if args.apply else "Eligible", f"{amount / 1e6:.1f} MB")
