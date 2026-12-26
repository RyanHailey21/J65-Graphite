import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from tools import prusa_release as release


class PrusaSets(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "ARC-08"
        self.folder.mkdir()
        self.config = dict(
            tag="arc-08",
            release_id=8,
            commit="b" * 40,
            pieces=3,
            groups={"default": ["Frame", "Bracket"]},
            sources=["hashes.txt"],
            notes=["Prototype only."],
            guide="Assembly.md",
        )
        self.config_file = self.folder / "prusa.json"
        self.config_file.write_text(json.dumps(self.config))
        self.plan = release.load_plan("ARC-08", self.root)
        self.src = self.root / "groups"
        self.src.mkdir()
        self.dest = self.root / "complete"
        self.selection = (["MK4S"], [("PETG", 4)])

    def fixture(self, flow=1, estimate="36m 30s"):
        data = f"""M862.1 P0.4 A0 F{flow}
M862.3 P "MK4S"
; printer_model = MK4S
; filament_type = PETG
; fill_density = 4%
; perimeters = 2
; fill_pattern = gyroid
; nozzle_diameter = 0.4
; estimated printing time (normal mode) = {estimate}
; filament used [g] = 10.50
""".encode()
        source = self.src / "ARC08-MK4S-PETG-I4.zip"
        lines = []
        with ZipFile(source, "w") as z:
            for plate in ("Frame", "Bracket"):
                stem = f"ARC08-MK4S-HF04-PETG-I4-{plate}"
                for ext in (".gcode", ".3mf", ".png"):
                    z.writestr(stem + ext, data)
                lines.append(f"{hashlib.sha256(data).hexdigest()}  {stem}.gcode")
        lines.append(f"{release.digest(source)}  {source.name}")
        (self.folder / "hashes.txt").write_text("\n".join(lines))
        return source

    def test_multiday_estimate(self):
        self.fixture(estimate="1d 2h 3m 4s")
        rows = release.build_sets(self.plan, self.src, self.dest, *self.selection)
        self.assertIn("52h 06m 08s", rows[0])

    def test_invalid_estimates(self):
        for estimate in ("", "0s", "1d 3h extra", "3h2h", "15m 3"):
            with self.subTest(estimate=estimate), self.assertRaises(ValueError):
                release.print_seconds(estimate)

    def test_registered_release_manifests(self):
        plan = release.load_plan("ARC-07")
        groups = release.hashes(plan, plan["sources"])
        approved = release.hashes(plan, ["Complete/Complete-SHA256SUMS.txt"])
        self.assertEqual(sum(name.endswith(".zip") for name in groups), 48)
        self.assertEqual(len(approved), 16)

    def test_selection(self):
        inputs = dict(
            coreone=True,
            mk4is=False,
            mk4s=False,
            xlis=True,
            material="PLA",
            infill="Both",
        )
        self.assertEqual(
            release.select(inputs), (["COREONE", "XLIS"], [("PLA", 4), ("PLA", 10)])
        )
        with self.assertRaises(ValueError):
            release.select(dict(inputs, coreone=False, xlis=False))

    def test_revision_validation(self):
        for invalid in ("../ARC-07", "ARC-09", "ARC-08/..", "arc-08"):
            with self.assertRaises(ValueError):
                release.load_plan(invalid, self.root)
        self.config["groups"]["More"] = ["Frame"]
        self.config_file.write_text(json.dumps(self.config))
        with self.assertRaises(ValueError):
            release.load_plan("ARC-08", self.root)

    def test_future_revision_and_partial_approval(self):
        self.fixture()
        rows = release.build_sets(self.plan, self.src, self.dest, *self.selection)
        self.assertIn("1h 13m 00s", rows[0])
        name = "ARC08-Complete-MK4S-PETG-I4.zip"
        with ZipFile(self.dest / name) as z:
            self.assertEqual(len(z.namelist()), 8)
            self.assertIn(b"2 plates, 3 printed pieces", z.read("README.txt"))
            self.assertNotIn(b"ARC-07", z.read("README.txt"))
        manifest = "Complete-SHA256SUMS.txt"
        (self.folder / "Complete").mkdir()
        (self.folder / "Complete" / manifest).write_bytes(
            (self.dest / manifest).read_bytes()
        )
        expected = release.approved(self.plan, self.dest, *self.selection)
        self.assertEqual(list(expected), [name])
        with patch.object(
            release,
            "inventory",
            return_value={name: {"digest": "sha256:" + expected[name]}},
        ), patch.object(release.urllib.request, "urlopen") as upload:
            release.append(self.plan, self.dest, *self.selection)
            upload.assert_not_called()
        with self.assertRaises(ValueError):
            release.missing({name: {"digest": "different"}}, expected)
        (self.dest / name).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            release.approved(self.plan, self.dest, *self.selection)

    def test_changed_input(self):
        self.fixture().write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "Source digest"):
            release.build_sets(self.plan, self.src, self.dest, *self.selection)

    def test_incorrect_flow(self):
        self.fixture(flow=0)
        with self.assertRaisesRegex(ValueError, "nozzle"):
            release.build_sets(self.plan, self.src, self.dest, *self.selection)

    def test_release_guard(self):
        target = dict(
            id=8,
            tag_name="arc-08",
            target_commitish="b" * 40,
            draft=False,
            prerelease=True,
        )
        for override in (
            dict(id=9),
            dict(tag_name="rev-k"),
            dict(prerelease=False),
            dict(immutable=True),
        ):
            with patch.object(
                release, "api", return_value=target | override
            ), self.assertRaises(ValueError):
                release.inventory(self.plan)
        moved_tag = [{"ref": "refs/tags/arc-08", "object": {"sha": "a" * 40}}]
        for draft in (False, True):
            with patch.object(
                release, "api", side_effect=[target | {"draft": draft}, moved_tag]
            ), self.assertRaisesRegex(ValueError, "moved"):
                release.inventory(self.plan)
        correct_tag = [{"ref": "refs/tags/arc-08", "object": {"sha": "b" * 40}}]
        with patch.object(
            release,
            "api",
            side_effect=[target | {"target_commitish": "main"}, correct_tag, []],
        ):
            self.assertEqual(release.inventory(self.plan), {})
        with patch.object(
            release,
            "api",
            side_effect=[target | {"draft": True, "target_commitish": "main"}, []],
        ), self.assertRaisesRegex(ValueError, "Draft target"):
            release.inventory(self.plan)

    def test_pagination(self):
        target = dict(
            id=8,
            tag_name="arc-08",
            target_commitish="b" * 40,
            draft=True,
            prerelease=False,
        )
        page = [dict(name=str(i), state="uploaded") for i in range(101)]
        prefix_tag = [{"ref": "refs/tags/arc-08-older", "object": {"sha": "a" * 40}}]
        with patch.object(
            release, "api", side_effect=[target, prefix_tag, page[:100], page[100:]]
        ):
            self.assertEqual(len(release.inventory(self.plan)), 101)

    def test_write_requires_explicit_main_dispatch(self):
        inputs = dict(
            revision="ARC-07", mk4s=True, material="PLA", infill="4", append=True
        )
        env = dict(
            GITHUB_EVENT_NAME="workflow_dispatch",
            GITHUB_REPOSITORY=release.REPO,
            GITHUB_REF="refs/heads/main",
            PRINT_INPUTS=json.dumps(inputs),
        )
        for change in (
            dict(GITHUB_EVENT_NAME="push"),
            dict(GITHUB_REF="refs/heads/test"),
            dict(GITHUB_REPOSITORY="other/repo"),
            dict(PRINT_INPUTS=json.dumps(dict(inputs, append=False))),
        ):
            with patch.object(release.os, "environ", env | change), patch(
                "sys.argv", ["prusa_release", "append"]
            ), patch.object(release, "append") as write:
                with self.assertRaisesRegex(ValueError, "explicit dispatch"):
                    release.main()
                write.assert_not_called()
