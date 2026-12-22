"""Reproduce the reviewed ARC-07 files or populate their existing GitHub draft."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
import urllib.request
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

SOURCE = Path(__file__).resolve().parents[1] / "Print/ARC-07"
DRAFT = 491431631
TAG = "arc-07-prusa-petg"
BASE = "b85e29629b09c4fc4eb58f00a37ce347d1413aa2"
REPO = "RyanHailey21/J65-Graphite"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest():
    sums = SOURCE / "SHA256SUMS.txt"
    entries = {name: sha for sha, name in
               (line.split("  ", 1) for line in sums.read_text().splitlines())}
    entries[sums.name] = digest(sums)
    if len(entries) != 42 or any(Path(name).name != name for name in entries):
        raise ValueError("Invalid ARC-07 inventory")
    return entries


class ReviewedLayers:
    """Keep only byte-identical layers when the slicer varies seam order."""

    def __init__(self, project):
        timing = project.with_suffix(".timing.json.gz")
        self.schedule = json.loads(gzip.decompress(timing.read_bytes())) if timing.exists() else None
        self.matched = {}
        self.features = {}

    def collect(self, data):
        if not self.schedule:
            return None
        # M73 display updates and time estimates depend on every preceding move.
        data = re.sub(rb"^M73 [^\n]*\n", b"", data, flags=re.MULTILINE)
        start = data.index(b"; filament used [mm] = ") + len(b"; filament used [mm] = ")
        end = data.index(b"; prusaslicer_config = begin", start)
        data = data[:start] + self.schedule["statistics"].encode("ascii") + data[end:]
        candidates = data.split(b";LAYER_CHANGE")
        expected = self.schedule["layers"]
        if len(candidates) != len(expected):
            raise ValueError("Layer count changed")
        rates = iter(self.schedule["feed_mm_min"])
        speed = re.compile(rb"^G1 F[0-9.]+$", re.MULTILINE)
        for index, (layer, (sha, count)) in enumerate(zip(candidates, expected)):
            values = [next(rates) for _ in range(count)]
            if index in self.matched:
                continue
            # Independent islands near the tops of the jaws may be visited
            # in different orders. Accept only complete, reviewed features.
            order = self.schedule["features"].get(str(index))
            if order:
                for feature in re.split(rb"(?=;TYPE:|;WIPE_END|;WIPE_START)", layer):
                    self.features[hashlib.sha256(feature).hexdigest()] = feature
                if all(key in self.features for key in order):
                    layer = b"".join(self.features[key] for key in order)
            if hashlib.sha256(layer).hexdigest() != sha:
                if len(speed.findall(layer)) != count:
                    continue
                # Restore cooling feed rates only, never coordinates or extrusion.
                values = iter(values)
                layer = speed.sub(lambda _: b"G1 F" + next(values).encode("ascii"), layer)
            if hashlib.sha256(layer).hexdigest() == sha:
                self.matched[index] = layer
        if len(self.matched) != len(expected):
            print("Missing reviewed layers:", sorted(set(range(len(expected))) - self.matched.keys()), flush=True)
            return None
        data = b";LAYER_CHANGE".join(self.matched[i] for i in range(len(expected)))
        lines = data.split(b"\n")
        for index, silent, percent, minutes in self.schedule["progress"]:
            mode, remaining = ("Q", "S") if silent else ("P", "R")
            lines.insert(index, f"M73 {mode}{percent} {remaining}{minutes}".encode("ascii"))
        return b"\n".join(lines)


def build(folder, slicer):
    folder.mkdir(parents=True, exist_ok=True)
    expected = manifest()
    for name in ("Plate-layouts.png", "SHA256SUMS.txt"):
        shutil.copyfile(SOURCE / name, folder / name)
    archives = json.loads((SOURCE / "archive.json").read_text())
    # The original work-printer batch ran four PrusaSlicer processes together.
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(build_bundle, folder, slicer, expected, bundle, members)
                for bundle, members in archives.items()]
        for job in jobs:
            job.result()


def build_bundle(folder, slicer, expected, bundle, members):
    src = SOURCE / Path(bundle).stem
    with zipfile.ZipFile(folder / bundle, "w") as archive:
        for name, (stamp, *header) in members.items():
            path = src / name
            if path.suffix == ".gcode":
                project = path.with_suffix(".3mf")
                path = folder / name
                # Arachne may choose a different seam on a fresh run.
                # A different extrusion or move must never pass review.
                layers = ReviewedLayers(project)
                for attempt in range(1, 65):
                    print("Slicing", name, "attempt", attempt, flush=True)
                    # Vary parallelism if worker scheduling changes seam order.
                    threads = (0, 0, 1, 2, 3, 4)[(attempt - 1) % 6]
                    options = ["--threads", str(threads)] if threads else []
                    subprocess.run([slicer, *options, "--dont-arrange", "--export-gcode",
                                    "-o", path, project], check=True, stdout=subprocess.DEVNULL)
                    first, body = path.read_bytes().split(b"\n", 1)
                    if not first.startswith(b"; generated by PrusaSlicer 2.9.2 on "):
                        raise ValueError("Unexpected slicer version")
                    reviewed = header[0].encode("ascii") + b"\n" + body
                    if hashlib.sha256(reviewed).hexdigest() != expected[name]:
                        reviewed = layers.collect(reviewed)
                    if reviewed and hashlib.sha256(reviewed).hexdigest() == expected[name]:
                        path.write_bytes(reviewed)
                        break
                else:
                    raise ValueError(f"Toolpaths differ from review: {name}")
            info = zipfile.ZipInfo(name, tuple(stamp))
            info.external_attr = 0o100600 << 16
            archive.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED, 2)
    if digest(folder / bundle) != expected[bundle]:
        raise ValueError(f"Archive differs from review: {bundle}")


def verify(folder):
    expected = manifest()
    if {p.name for p in folder.iterdir()} != set(expected):
        raise ValueError("Missing or unexpected files")
    for name, sha in expected.items():
        if digest(folder / name) != sha:
            raise ValueError(f"Checksum mismatch: {name}")
    return expected


def missing(expected):
    raw = subprocess.check_output(["gh", "api", f"repos/{REPO}/releases/{DRAFT}"])
    release = json.loads(raw)
    if not (release["draft"] and release["prerelease"] and release["tag_name"] == TAG
            and release["target_commitish"] == BASE):
        raise ValueError("Release is no longer the intended ARC-07 draft")
    found = set()
    for asset in release["assets"]:
        name = asset["name"]
        if (name not in expected or asset["state"] != "uploaded"
                or asset.get("digest") != "sha256:" + expected[name]):
            raise ValueError(f"Unexpected or unverified draft asset: {name}")
        found.add(name)
    return sorted(expected.keys() - found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "verify", "upload"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--slicer", default="prusa-slicer")
    args = parser.parse_args()
    if args.mode == "build":
        build(args.folder, args.slicer)
    expected = verify(args.folder)
    print("Verified all 42 local assets")
    if args.mode == "upload":
        names = missing(expected)
        for name in names:
            # Address the checked draft by ID, even if the tag is later reused.
            url = f"https://uploads.github.com/repos/{REPO}/releases/{DRAFT}/assets"
            request = urllib.request.Request(
                f"{url}?name={name}", data=(args.folder / name).read_bytes(),
                headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                         "Content-Type": "application/octet-stream"},
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                asset = json.load(response)
            if asset["name"] != name or asset.get("digest") != "sha256:" + expected[name]:
                raise ValueError(f"Unexpected GitHub upload result for {name}")
            print("Verified", name, flush=True)
        if missing(expected):
            raise ValueError("Incomplete draft upload")
        print("All 42 GitHub digests match. Release remains a draft.")


if __name__ == "__main__":
    main()
