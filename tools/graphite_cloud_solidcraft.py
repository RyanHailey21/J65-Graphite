"""Install the latest stable official SolidCraft CLI for a Linux cloud user."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import tarfile
import tempfile

REPO = "https://github.com/tangency-labs/solidcraft"
RELEASE_API = "https://api.github.com/repos/tangency-labs/solidcraft/releases/latest"
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+")
ARCHES = {"x86_64": "x86_64", "aarch64": "aarch64", "arm64": "aarch64"}


def release_asset(data, machine):
    """Accept only an official, stable release and exact platform archive."""
    tag = data.get("tag_name", "")
    if data.get("draft") is not False or data.get("prerelease") is not False:
        raise ValueError("Expected the latest non-draft stable release")
    if not tag.startswith("v") or not VERSION.fullmatch(tag[1:]):
        raise ValueError("Unexpected SolidCraft release tag")
    version = tag[1:]
    arch = ARCHES.get(machine)
    if arch is None:
        raise ValueError(f"Unsupported Linux machine: {machine}")
    name = f"solidcraft-cli-{version}-linux-{arch}.tar.gz"
    url = f"{REPO}/releases/download/{tag}/{name}"
    assets = [a for a in data.get("assets", []) if a.get("name") == name]
    if len(assets) != 1 or assets[0].get("browser_download_url") != url:
        raise ValueError("Missing or unexpected official CLI archive")
    digest = assets[0].get("digest") or ""
    if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Official asset SHA-256 not available")
    return version, url, digest.removeprefix("sha256:")


def download(url, path):
    subprocess.run(
        ["curl", "--disable", "--fail", "--silent", "--show-error", "--location",
         "--proto", "=https", "--proto-redir", "=https", "--retry", "2",
         "--connect-timeout", "20", "--max-time", "900",
         "--output", str(path), url],
        check=True, stdin=subprocess.DEVNULL,
    )


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract_cli(archive, destination):
    """Extract only the expected regular file, never archive-supplied paths."""
    with tarfile.open(archive, "r:gz") as package:
        binaries = [m for m in package.getmembers()
                    if m.isfile() and PurePosixPath(m.name).name == "solidcraft-cli"]
        if len(binaries) != 1:
            raise ValueError("Expected exactly one regular solidcraft-cli file")
        with package.extractfile(binaries[0]) as source, destination.open("xb") as out:
            shutil.copyfileobj(source, out)
    destination.chmod(0o755)


def validate_cli(binary, version, full=False):
    reported = subprocess.check_output([str(binary), "--version"], text=True,
                                       stdin=subprocess.DEVNULL, timeout=30).strip()
    if version not in VERSION.findall(reported):
        raise ValueError(f"CLI version mismatch: expected {version}, got {reported}")
    if full:
        for command in ("commands", "skill"):
            subprocess.run([str(binary), command], check=True, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, timeout=30)
    print(reported)


def main():
    if platform.system() != "Linux":
        raise SystemExit("Cloud SolidCraft installer supports Linux only")
    home = Path.home()
    root = home / ".local/share/graphite-solidcraft"
    link = home / ".local/bin/solidcraft-cli"
    root.mkdir(parents=True, exist_ok=True)
    link.parent.mkdir(parents=True, exist_ok=True)
    # Do not overwrite an independently installed CLI in the user's bin directory.
    if link.exists() or link.is_symlink():
        if not link.is_symlink() or not link.resolve().is_relative_to(root.resolve()):
            raise SystemExit(f"Refusing to replace unmanaged CLI at {link}")
    with tempfile.TemporaryDirectory(prefix="graphite-solidcraft-", dir=root) as work:
        work = Path(work)
        metadata = work / "release.json"
        download(RELEASE_API, metadata)
        version, url, digest = release_asset(json.loads(metadata.read_text()), platform.machine())
        folder = root / version
        if folder.is_symlink():
            raise ValueError(f"Refusing symlink at SolidCraft version directory {folder}")
        binary = folder / "solidcraft-cli"
        receipt = folder / "receipt.json"
        cached = False
        if (not binary.is_symlink() and binary.is_file() and os.access(binary, os.X_OK)
                and not receipt.is_symlink() and receipt.is_file()):
            try:
                recorded = json.loads(receipt.read_text())
            except (ValueError, OSError):
                recorded = None
            cached = (isinstance(recorded, dict) and recorded.get("version") == version
                      and recorded.get("asset_sha256") == digest
                      and recorded.get("binary_sha256") == sha256(binary))
        if not cached:
            archive = work / "cli.tar.gz"
            download(url, archive)
            if sha256(archive) != digest:
                raise ValueError("SolidCraft release SHA-256 mismatch")
            candidate = work / "solidcraft-cli"
            extract_cli(archive, candidate)
            validate_cli(candidate, version, full=True)
            folder.mkdir(exist_ok=True)
            os.replace(candidate, binary)
            record = work / "receipt.json"
            record.write_text(json.dumps({"version": version, "asset_sha256": digest,
                                          "binary_sha256": sha256(binary)}, indent=2) + "\n")
            os.replace(record, receipt)
        else:
            validate_cli(binary, version)
        # Keep the versioned installed executable; update only the managed alias
        # after download, digest verification, and CLI smoke checks succeed.
        if not link.is_symlink() or link.resolve() != binary.resolve():
            with tempfile.TemporaryDirectory(prefix=".solidcraft-", dir=link.parent) as aliases:
                alias = Path(aliases) / link.name
                alias.symlink_to(binary)
                os.replace(alias, link)
        print(f"SolidCraft {version} | {'cache hit' if cached else 'installed'} | {digest}")


if __name__ == "__main__":
    main()
