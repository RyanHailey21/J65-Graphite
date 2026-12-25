"""Offline tests for the official-release selector and safe CLI extraction."""
import hashlib
import io
import json
import tarfile
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools import graphite_cloud_solidcraft as installer
from tools.graphite_cloud_solidcraft import extract_cli, release_asset, sha256


def release(version="0.68.0", arch="x86_64"):
    name = f"solidcraft-cli-{version}-linux-{arch}.tar.gz"
    return {"tag_name": f"v{version}", "draft": False, "prerelease": False,
            "assets": [{"name": name, "digest": "sha256:" + "a" * 64,
                        "browser_download_url":
                        f"https://github.com/tangency-labs/solidcraft/releases/download/v{version}/{name}"}]}


class InstallerTests(unittest.TestCase):
    def test_tracks_version_and_platform(self):
        for version, arch, machine in [("0.68.0", "x86_64", "x86_64"),
                                       ("0.69.1", "aarch64", "arm64")]:
            selected, url, digest = release_asset(release(version, arch), machine)
            self.assertEqual(selected, version)
            self.assertTrue(url.endswith(f"solidcraft-cli-{version}-linux-{arch}.tar.gz"))
            self.assertEqual(digest, "a" * 64)

    def test_refuses_untrusted_metadata(self):
        for field, value in [("draft", True), ("prerelease", True),
                             ("tag_name", "v0.68.0-rc1")]:
            data = release()
            data[field] = value
            with self.assertRaises(ValueError):
                release_asset(data, "x86_64")
        for field, value in [("browser_download_url", "https://example.org/cli"),
                             ("digest", None), ("name", "unrelated.tar.gz")]:
            data = release()
            data["assets"][0][field] = value
            with self.assertRaises(ValueError):
                release_asset(data, "x86_64")
        with self.assertRaises(ValueError):
            release_asset(release(), "riscv64")

    def test_extracts_only_the_binary_to_fixed_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "cli.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                for name, content in [("release/bin/solidcraft-cli", b"cli"),
                                      ("../../unexpected", b"ignore")]:
                    entry = tarfile.TarInfo(name)
                    entry.size = len(content)
                    tar.addfile(entry, io.BytesIO(content))
            output = root / "installed"
            extract_cli(archive, output)
            self.assertEqual(output.read_bytes(), b"cli")
            self.assertFalse((root / "unexpected").exists())
            self.assertEqual(sha256(output),
                             "99bb88401742848e032fd6f51709415fb6be169a72d2e5d7fc44289255160d3c")
            self.assertEqual(output.stat().st_mode & 0o777, 0o755)

    def test_refuses_duplicate_binaries(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "cli.tar.gz"
            with tarfile.open(archive, "w:gz") as tar:
                for name in ("a/solidcraft-cli", "b/solidcraft-cli"):
                    entry = tarfile.TarInfo(name)
                    entry.size = 1
                    tar.addfile(entry, io.BytesIO(b"x"))
            with self.assertRaises(ValueError):
                extract_cli(archive, root / "installed")

    def test_cache_reuse_repair_and_failed_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode="w:gz") as tar:
                entry = tarfile.TarInfo("release/solidcraft-cli")
                entry.size = 3
                tar.addfile(entry, io.BytesIO(b"cli"))
            archive_bytes = archive.getvalue()
            metadata = release()
            metadata["assets"][0]["digest"] = "sha256:" + hashlib.sha256(archive_bytes).hexdigest()

            def download(url, path):
                if url == installer.RELEASE_API:
                    path.write_text(json.dumps(metadata), encoding="utf-8")
                else:
                    path.write_bytes(archive_bytes)

            with (patch.object(Path, "home", return_value=home),
                  patch.object(installer.platform, "system", return_value="Linux"),
                  patch.object(installer.platform, "machine", return_value="x86_64"),
                  patch.object(installer, "download", side_effect=download) as transfer,
                  patch.object(installer, "validate_cli"), redirect_stdout(io.StringIO())):
                installer.main()
                alias = home / ".local/bin/solidcraft-cli"
                previous = alias.resolve()
                self.assertEqual(previous.read_bytes(), b"cli")
                self.assertEqual(transfer.call_count, 2)

                installer.main()
                self.assertEqual(transfer.call_count, 3)

                previous.with_name("receipt.json").write_bytes(b"invalid json")
                installer.main()
                self.assertEqual(transfer.call_count, 5)

                metadata = release("0.69.1")
                with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                    installer.main()
                self.assertEqual(alias.resolve(), previous)


if __name__ == "__main__":
    unittest.main()
