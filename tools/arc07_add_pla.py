"""Append only reviewed PLA assets to the published ARC-07 prerelease."""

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


def inventory(folder):
    sums = SOURCE / "PLA" / "PLA-SHA256SUMS.txt"
    expected = {
        name: sha
        for sha, name in (line.split("  ", 1) for line in sums.read_text().splitlines())
    }
    expected[sums.name] = digest(sums)
    names = {"PLA-Plate-layouts.png", sums.name}
    for machine in ("COREONE", "XLIS", "MK4IS", "MK4S"):
        nozzle = "HF04" if machine in ("COREONE", "MK4S") else "04"
        for density in (4, 10):
            names.add(f"ARC07-{machine}-PLA-I{density}.zip")
            for plate in ("Forearm-1-Sleeve", "Forearm-2", "Forks-Palm", "Cradle-Jaws"):
                names.add(f"ARC07-{machine}-{nozzle}-PLA-I{density}-{plate}.gcode")
    if set(expected) != names or {p.name for p in folder.iterdir()} != names:
        raise ValueError("PLA file list differs from review")
    for name, sha in expected.items():
        path = folder / name
        if path.is_symlink() or digest(path) != sha:
            raise ValueError(f"Unverified PLA file: {name}")
    return expected


def fetch(path):
    return json.loads(
        subprocess.check_output(["gh", "api", f"repos/{REPO}/releases/{path}"])
    )


def missing(pla):
    release = fetch(RELEASE_ID)
    if (
        release["draft"]
        or not release["prerelease"]
        or release["tag_name"] != TAG
        or release["target_commitish"] != BASE
        or fetch("latest")["tag_name"] != "rev-k-prusa-pla"
    ):
        raise ValueError("Unexpected ARC-07 or latest release state")
    petg = manifest()
    expected = petg | pla
    found = set()
    for asset in release["assets"]:
        name = asset["name"]
        if (
            name not in expected
            or asset["state"] != "uploaded"
            or asset.get("digest") != "sha256:" + expected[name]
        ):
            raise ValueError(f"Conflicting asset: {name}")
        found.add(name)
    if not found.issuperset(petg):
        raise ValueError("Incomplete PETG release")
    return sorted(pla.keys() - found)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--upload", action="store_true")
    args = parser.parse_args()
    pla = inventory(args.folder)
    names = missing(pla)
    print(f"Verified review set. {len(names)} PLA files remaining.")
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
            if asset["name"] != name or asset.get("digest") != "sha256:" + pla[name]:
                raise ValueError(f"Unexpected upload result for {name}")
            print("Verified", name, flush=True)
        if missing(pla):
            raise ValueError("Incomplete upload")
        print(
            "All 84 assets verified. ARC-07 remains a prerelease and Rev K is latest."
        )
