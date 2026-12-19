"""Record a print event or refresh once and push the status change to origin/main."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

report = Path(__file__).resolve().parents[1] / "Print" / "STATUS.md"
FIT_END = "<!-- end standalone fit jobs -->"
FIT_TABLE = """## Standalone fit jobs

Local time | File | SHA-256 | Event | Printer | Estimate | Filament | Last observed
--- | --- | --- | --- | --- | --- | --- | ---
""" + FIT_END


def latest_jobs(rows):
    """Index the last confirmed transfer per printer, including pre-log plates."""
    jobs = {}
    latest = {}
    for i, row in enumerate(rows):
        cells = [part.strip() for part in row.strip("|").split("|")]
        if (
            len(cells) == 6
            and "operator report" not in cells[4]
            and (match := re.search(r"<!-- job: (.+?) -->", cells[1]))
        ):
            jobs[cells[0].casefold()] = (match[1], i, 3)
        if len(cells) == 8 and cells[3] in {"Sent", "Restarted"}:
            printer = cells[4].casefold()
            # Production and fit tables are separate, each in event order.
            if cells[0] >= latest.get(printer, ""):
                jobs[printer] = (cells[1].strip("`"), i, 2)
                latest[printer] = cells[0]
    return jobs


def update(markdown, output, stamp):
    rows = markdown.splitlines()
    jobs = latest_jobs(rows)
    matched = set()
    for line in output.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6:
            continue
        printer, state, _, _, progress, filename = fields
        printer = printer.casefold()
        if printer not in jobs:
            continue
        expected, i, columns = jobs[printer]
        if expected != filename or "operator report" in rows[i] or "| Finished" in rows[i]:
            continue
        if state not in {
            "Printing",
            "Paused",
            "Pausing",
            "Cancelling",
            "Operational",
            "Error",
            "Starting",
            "Finishing",
        }:
            continue
        if progress != "-" and not (progress.endswith("%") and progress[:-1].isdigit()):
            continue
        if state == "Operational":
            state = "Idle, verify outcome"
        reading = f"{state} {progress}".removesuffix(" -")
        separator = " | " if columns == 3 else " at "
        rows[i] = rows[i].rsplit("|", columns)[0] + f"| {reading}{separator}{stamp} |"
        matched.add(printer)
    return "\n".join(rows) + "\n", matched


def record(markdown, event, path, printer, stamp, *, fit=False, receipt=None):
    marker = FIT_END if fit else "<!-- end print events -->"
    if fit and marker not in markdown:
        markdown = markdown.rstrip() + "\n\n" + FIT_TABLE + "\n"
    if markdown.count(marker) != 1:
        raise ValueError("Missing or duplicate print events marker")
    if not path.name.lower().endswith((".gcode", ".gcode.3mf", ".bgcode")):
        raise ValueError("Expected a sliced G-code file")
    if not re.fullmatch(r"[\w .()+-]+", path.name):
        raise ValueError("Use a simple shareable filename")
    if (event == "sent" or printer is not None) and not re.fullmatch(
        r"[\w .-]+", printer or ""
    ):
        raise ValueError("Use --printer with a printer nickname")

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        header = stream.read(65536)
        digest.update(header)
        tail = b""
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
            tail = (tail + block)[-65536:]
    if not header:
        raise ValueError("Empty slice")
    # OrcaSlicer stores estimates in the footer, Bambu Studio in the header.
    text = (
        (header + tail).decode("utf-8", errors="ignore")
        if path.suffix.lower() == ".gcode"
        else ""
    )
    duration = re.search(
        r"(?m)^; estimated printing time \(normal mode\) = ([0-9dhms .]+)", text
    )
    weight = re.search(
        r"(?m)^; total filament (?:weight|used) \[g\] [:=] ([0-9.]+)", text
    )
    estimate = duration[1].strip() if duration else "-"
    grams = weight[1] + " g" if weight else "-"
    if receipt is not None:
        expected = dict(printer=printer.casefold(), file=path.name, state="Printing",
                        sha256=digest.hexdigest(), bytes=path.stat().st_size)
        if receipt != expected:
            raise ValueError("OctoPrint receipt does not match printer, file or contents. Do not resend.")
    before, after = markdown.split(marker)
    # Without the leading pipe these GitHub table rows never enter the
    # numbered production evidence parser. Match both filename and hash.
    if fit and event == "sent":
        identity = f"| `{path.name}` | {digest.hexdigest()} | Sliced |"
        if not any(identity in line and not line.startswith("|")
                   for line in before.rsplit("## Standalone fit jobs\n", 1)[-1].splitlines()):
            raise ValueError("Missing matching standalone slice. Do not resend the job.")
    details = f"| `{path.name}` | {digest.hexdigest()} | {event.title()} | {printer or '-'} | {estimate} | {grams} |"
    last = before.rstrip().rpartition("\n")[2]
    if last.rsplit("|", 2)[0].endswith(details[:-1]):
        return markdown
    prefix = "" if fit else "| "
    state = f"Printing at {stamp}" if receipt is not None else "-"
    return f"{before}{prefix}{stamp} {details} {state} |\n{marker}{after}"


def refresh(old, stamp):
    cli = shutil.which("erb335-printers")
    if not cli:
        raise SystemExit("Install erb335-printers to refresh the lab jobs.")
    output = subprocess.check_output(
        [cli, "status", "--octoprint"], text=True, timeout=45
    )
    new, matched = update(old, output, stamp)
    for printer in latest_jobs(old.splitlines()):
        print(
            printer,
            "matched" if printer in matched else "unverified, kept previous reading",
        )
    if not matched:
        raise SystemExit(1)
    return new


def save_status(path, new, local=False):
    root = path.parents[1]
    name = path.relative_to(root).as_posix()

    def git(*args):
        return subprocess.check_output(
            ["git", *args], cwd=root, text=True, timeout=45
        ).strip()

    # Save the event even when Git or the network is unavailable.
    reason = None
    try:
        if local:
            return
        if git("branch", "--show-current") != "main":
            reason = "outside main"
        elif git("status", "--porcelain", "--", name):
            reason = "existing edits to the print log"
        elif git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
            reason = "main differs from origin/main"
        elif not git("config", "user.email").endswith("@users.noreply.github.com"):
            reason = "GitHub no-reply email required for public commits"
    finally:
        path.write_text(new, encoding="utf-8")

    if reason:
        raise SystemExit(f"Saved locally. Automatic push skipped due to {reason}.")
    git("commit", "--only", "-m", "Update J65 print status", "--", name)
    commit = git("rev-parse", "HEAD")
    git("push", "--quiet", "origin", f"{commit}:refs/heads/main")
    return commit


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(report.parents[1]))
    from tools.revision import verify_revision
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Skip Git commit and push")
    commands = parser.add_subparsers(dest="event")
    for name in ("sliced", "sent"):
        command = commands.add_parser(name)
        command.add_argument("file", type=Path)
        command.add_argument("--printer", required=name == "sent")
        command.add_argument("--fit", action="store_true", help="Standalone fit plate outside production evidence")
        if name == "sent":
            command.add_argument("--from-ender", action="store_true", help="Verify a lab Ender start receipt from stdin")
    args = parser.parse_args()
    if args.event:
        try:
            receipt = None
            if getattr(args, "from_ender", False):
                receipt = json.load(sys.stdin)
                if not isinstance(receipt, dict):
                    raise ValueError("Expected an Ender start receipt")
            # The upload can block the receipt stream. Read the log after
            # it arrives so updates during the upload survive.
            old = report.read_text(encoding="utf-8")
            stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
            new = record(old, args.event, args.file, args.printer, stamp,
                         fit=args.fit, receipt=receipt)
        except (ValueError, OSError) as exc:
            parser.error(f"{exc}. Check the live job before any retry. Never resend to repair a log.")
    else:
        old = report.read_text(encoding="utf-8")
        stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
        new = refresh(old, stamp)
    if new != old:
        try:
            verify_revision(new)
            commit = save_status(report, new, args.local)
            if commit:
                print(f"Published {report.name} at {commit[:7]}")
        except ValueError as exc:
            parser.error(f"{exc}. Check the log and record the slice before its transfer. Never resend a job.")
        except (subprocess.SubprocessError, FileNotFoundError) as exc:
            raise SystemExit(
                f"Check {report.name} and git status before retrying Git. "
                f"Never resend a print to retry publication. {exc}"
            ) from exc
