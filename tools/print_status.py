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


if __name__ == "__main__":
    cli = shutil.which("erb335-printers")
    if not cli:
        raise SystemExit("Install erb335-printers to refresh the lab jobs.")
    output = subprocess.check_output(
        [cli, "status", "--octoprint"], text=True, timeout=45
    )
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %z")
    old = report.read_text(encoding="utf-8")
    new, matched = update(old, output, stamp)
    if new != old:
        report.write_text(new, encoding="utf-8")
    for printer in jobs:
        print(printer, "matched" if printer in matched else "unverified, kept previous reading")
    if not matched:
        raise SystemExit(1)
