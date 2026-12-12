"""Record production print events or read the current lab jobs once."""
import argparse
import hashlib
import re
from pathlib import Path
import subprocess
import shutil
from datetime import datetime

report = Path(__file__).resolve().parents[1] / "Print" / "STATUS.md"
jobs = {
    "kate": "J65-Graphite-P01-Smooth-PLA-Kate.gcode",
    "steve": "J65-Graphite-P04-PLA-Steve.gcode",
    "saed": "J65-Graphite-P03-P10-PLA-Saed.gcode",
}


def update(markdown, output, stamp):
    rows = markdown.splitlines()
    matched = set()
    for line in output.splitlines():
        fields = line.split()
        if len(fields) != 6:
            continue
        printer, state, _, _, progress, filename = fields
        if jobs.get(printer) != filename:
            continue
        if state not in {"Printing", "Paused", "Pausing", "Cancelling", "Operational", "Error", "Starting", "Finishing"}:
            continue
        if progress != "-" and not (progress.endswith("%") and progress[:-1].isdigit()):
            continue
        if state == "Operational":
            state = "Idle, verify outcome"
        for i, row in enumerate(rows):
            if row.startswith(f"| {printer.title()} |"):
                rows[i] = row.rsplit("|", 3)[0] + f"| {state} {progress} | {stamp} |"
                matched.add(printer)
                break
    return "\n".join(rows) + "\n", matched


def record(markdown, event, path, printer, stamp):
    marker = "<!-- end print events -->"
    if markdown.count(marker) != 1:
        raise ValueError("Missing or duplicate print events marker")
    if not path.name.lower().endswith((".gcode", ".gcode.3mf", ".bgcode")):
        raise ValueError("Expected a sliced G-code file")
    if not re.fullmatch(r"[\w .()+-]+", path.name):
        raise ValueError("Use a simple shareable filename")
    if (event == "sent" or printer is not None) and not re.fullmatch(r"[\w .-]+", printer or ""):
        raise ValueError("Use --printer with a printer nickname")

    digest = hashlib.sha256()
    with path.open("rb") as stream:
        header = stream.read(65536)
        digest.update(header)
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if not header:
        raise ValueError("Empty slice")
    text = header.decode("utf-8", errors="ignore") if path.suffix.lower() == ".gcode" else ""
    duration = re.search(r"(?m)^; estimated printing time \(normal mode\) = ([0-9dhms .]+)", text)
    weight = re.search(r"(?m)^; total filament weight \[g\] : ([0-9.]+)", text)
    estimate = duration[1].strip() if duration else "-"
    grams = weight[1] + " g" if weight else "-"
    before, after = markdown.split(marker)
    details = f"| `{path.name}` | {digest.hexdigest()[:12]} | {event.title()} | {printer or '-'} | {estimate} | {grams} |"
    if before.rstrip().endswith(details):
        return markdown
    return f"{before}| {stamp} {details}\n{marker}{after}"


def refresh(old, stamp):
    cli = shutil.which("erb335-printers")
    if not cli:
        raise SystemExit("Install erb335-printers to refresh the lab jobs.")
    output = subprocess.check_output(
        [cli, "status", "--octoprint"], text=True, timeout=45
    )
    new, matched = update(old, output, stamp)
    for printer in jobs:
        print(printer, "matched" if printer in matched else "unverified, kept previous reading")
    if not matched:
        raise SystemExit(1)
    return new


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="event")
    for name in ("sliced", "sent"):
        command = commands.add_parser(name)
        command.add_argument("file", type=Path)
        command.add_argument("--printer", required=name == "sent")
    args = parser.parse_args()
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
    old = report.read_text(encoding="utf-8")
    if args.event:
        try:
            new = record(old, args.event, args.file, args.printer, stamp)
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
    else:
        new = refresh(old, stamp)
    if new != old:
        report.write_text(new, encoding="utf-8")
