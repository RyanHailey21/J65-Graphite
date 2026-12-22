"""Append only reviewed ARC-07 packages to the published ARC-07 prerelease."""

import argparse
import json
import os
import urllib.request
import subprocess
from pathlib import Path

from tools.arc07_release import (
    BASE,
    DRAFT as RELEASE_ID,
    REPO,
    SOURCE,
    TAG,
    digest,
    manifest,
)


def checksums(group):
    sums = SOURCE / group / f"{group}-SHA256SUMS.txt"
    expected = {
        name: sha
        for sha, name in (line.split("  ", 1) for line in sums.read_text().splitlines())
    }
    expected[sums.name] = digest(sums)
    return expected


def inventory(folder, group="Links"):
    expected = checksums(group)
    plates = (
        ("Ribbed-deck",)
        if group == "Base"
        else ("Upper-Keyed-Ties-Locks", "Drive-Level-Rods-Locks")
    )
    names = {
        f"{group}-PLA-layouts.png",
        f"{group}-PETG-layouts.png",
        f"{group}-SHA256SUMS.txt",
    }
    for machine in ("COREONE", "XLIS", "MK4IS", "MK4S"):
        nozzle = "HF04" if machine in ("COREONE", "MK4S") else "04"
        for density in (4, 10):
            for material in ("PLA", "PETG"):
                names.add(f"ARC07-{group}-{machine}-{material}-I{density}.zip")
                for plate in plates:
                    names.add(
                        f"ARC07-{machine}-{nozzle}-{material}-I{density}-{plate}.gcode"
                    )
    if group == "Complete":
        from tools.arc07_complete import PRINTERS, OPTIONS

        names = {"Complete-SHA256SUMS.txt"} | {
            f"ARC07-Complete-{printer}-{mat}-I{density}.zip"
            for printer in PRINTERS
            for mat, density in OPTIONS
        }
    if set(expected) != names or {p.name for p in folder.iterdir()} != names:
        raise ValueError("plate file list differs from review")
    for name, sha in expected.items():
        path = folder / name
        if path.is_symlink() or digest(path) != sha:
            raise ValueError(f"Unverified plate file: {name}")
    return expected


def fetch(path):
    return json.loads(
        subprocess.check_output(["gh", "api", f"repos/{REPO}/releases/{path}"])
    )


def assets():
    page = 1
    while True:
        items = fetch(f"{RELEASE_ID}/assets?per_page=100&page={page}")
        yield from items
        if len(items) < 100:
            break
        page += 1


def missing(batch, group="Links"):
    release = fetch(RELEASE_ID)
    if (
        release["id"] != RELEASE_ID
        or release["draft"]
        or not release["prerelease"]
        or release["tag_name"] != TAG
        or release["target_commitish"] != BASE
        or fetch("latest")["tag_name"] != "rev-k-prusa-pla"
    ):
        raise ValueError("Unexpected ARC-07 or latest release state")
    original = manifest() | checksums("PLA")
    if group in ("Base", "Complete"):
        original |= checksums("Links")
    if group == "Complete":
        original |= checksums("Base")
    if (
        len(original) != {"Links": 84, "Base": 135, "Complete": 170}[group]
        or original.keys() & batch.keys()
    ):
        raise ValueError("Unexpected original inventory")
    expected = original | batch
    found = set()
    for asset in assets():
        name = asset["name"]
        if (
            name in found
            or name not in expected
            or asset["state"] != "uploaded"
            or asset.get("digest") != "sha256:" + expected[name]
        ):
            raise ValueError(f"Conflicting asset: {name}")
        found.add(name)
    if not found.issuperset(original):
        raise ValueError("Incomplete original release")
    return sorted(batch.keys() - found)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--upload", action="store_true")
    parser.add_argument(
        "--group", choices=["Links", "Base", "Complete"], default="Links"
    )
    args = parser.parse_args()
    batch = inventory(args.folder, args.group)
    names = missing(batch, args.group)
    print(f"Verified review set. {len(names)} plate files remaining.")
    if args.upload:
        for name in names:
            url = f"https://uploads.github.com/repos/{REPO}/releases/{RELEASE_ID}/assets?name={name}"
            request = urllib.request.Request(
                url,
                data=(args.folder / name).read_bytes(),
                headers={
                    "Authorization": "Bearer " + os.environ["GH_TOKEN"],
                    "Content-Type": "application/octet-stream",
                },
            )
            with urllib.request.urlopen(request, timeout=240) as response:
                asset = json.load(response)
            if asset["name"] != name or asset.get("digest") != "sha256:" + batch[name]:
                raise ValueError(f"Unexpected upload result for {name}")
            print("Verified", name, flush=True)
        if missing(batch, args.group):
            raise ValueError("Incomplete upload")
        print("All assets verified. ARC-07 remains a prerelease and Rev K is latest.")
