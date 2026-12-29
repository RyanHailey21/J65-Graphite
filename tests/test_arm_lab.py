"""Exercise lab planning and failure paths without CAD, printers or Git writes."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools import arm_lab as lab

WALL = (1, 0.24, "Outer wall", 12, 10, 13, 10)
BRIM = (1, 0.24, "Brim", 6, 18, 2.2, 18)


class LabPlan(unittest.TestCase):
    def test_reused_filename_requires_review(self):
        def event(sha, action):
            return f"date | plate.gcode | {sha * 64} | {action} | Steve | - | - | - |\n"
        log = event("a", "Sliced") + event("a", "Sent") + event("b", "Sliced")
        self.assertIn("review", lab.transfers(log)["plate.gcode"])
        self.assertIn("review", lab.transfers(log + event("a", "Restarted"))["plate.gcode"])
        self.assertEqual(lab.transfers(log + event("b", "Sent"))["plate.gcode"], "sent")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = lab.WAVES["base"][0]

    def test_engine_uses_installed_or_explicit_orca_with_matching_profiles(self):
        core, preview = Mock(), Mock()
        orca = self.root / "orca-slicer.exe"
        orca.touch()
        bambu = self.root / "bambu-studio.exe"
        bambu.touch()
        with (patch.dict("sys.modules", slicer_core=core, gcode_preview=preview),
              patch.object(lab.sys, "path", [])):
            for invalid in (None, str(bambu), str(self.root / "missing/orca-slicer.exe")):
                core.ORCA_EXE = invalid
                with self.assertRaises(FileNotFoundError):
                    lab.engine(self.root, None)
            core.ORCA_EXE = str(orca)
            self.assertEqual(lab.engine(self.root, None), (core, preview.parse))
            core.configure_slicer.assert_not_called()
            lab.engine(self.root, orca)
            core.configure_slicer.assert_called_once_with(orca.resolve())
            self.assertEqual(lab.sys.path, [str(self.root)])

    def test_inventory_and_profiles(self):
        jobs = [j for group in lab.WAVES.values() for j in group]
        self.assertCountEqual([j.plate for j in jobs], lab.PLATES)
        self.assertEqual(
            [sum(j.pieces for j in g) for g in lab.WAVES.values()], [22, 2, 18]
        )
        self.assertEqual(self.deck.pieces, 1 + 1 + 2 + 4)
        for job in jobs:
            opts = lab.options(job)
            self.assertEqual(job.material, "PETG" if job.printer == "Steve" else "PLA")
            self.assertEqual(opts["enable_support"], job.plate != lab.FORKS)
            self.assertFalse(opts["arrange"] or opts["auto_orient"])
            self.assertEqual((opts["wall_loops"], opts["shell_layers"]), (2, 2))
            self.assertEqual(opts["infill_density"], 4)

    def test_spares_are_explicit_and_rehearsal_is_private(self):
        self.assertNotIn(lab.SPARES, [j for jobs in lab.WAVES.values() for j in jobs])
        self.assertEqual(lab.SPARES.pieces, 81)
        opts = lab.options(lab.SPARES)
        self.assertEqual(opts["layer_height"], 0.25)
        self.assertEqual((opts["wall_loops"], opts["shell_layers"]), (2, 2))
        self.assertEqual(opts["infill_density"], 4)
        self.assertFalse(opts["arrange"])
        self.assertNotIn("arrange", opts["extra_options"])
        self.assertFalse(opts["enable_support"] or opts["auto_orient"])
        for mode, dest in [("--verify", None), ("--prepare", lab.BUILD / "lab")]:
            with (
                patch.object(lab, "engine", return_value=(None, None)),
                patch.object(lab, "prepare") as prep,
                patch("sys.argv", ["arm_lab", mode, "spares"]),
            ):
                lab.main()
                prep.assert_called_once_with(
                    [lab.SPARES], None, None, destination=dest, local=False
                )

    def test_rehearse_single_regular_wave(self):
        with (
            patch.object(lab, "engine", return_value=(None, None)),
            patch.object(lab, "prepare") as prep,
            patch("sys.argv", ["arm_lab", "--verify", "wrist"]),
        ):
            lab.main()
            prep.assert_called_once_with(
                lab.WAVES["wrist"], None, None, destination=None, local=False
            )

    def test_sorting_key_requires_deposition_at_expected_location_and_height(self):
        sample = (
            ";Z:0.24\n; printing object Tube id:0 copy 0\n"
            "G1 X10 Y20 E.1\n;Z:54.99\nG1 X10 Y20 E.1"
        )
        dims = {"Tube_A": (8, 8, 55)}
        with patch.object(lab.arm_spares, "LAYOUT", [("Tube_A", 10, 20)]):
            lab.arm_spares.verify_paths(sample, dims)
            for invalid in (
                "",
                sample.replace("X10", "X21"),
                sample.replace("id:0", "id:1"),
                sample.replace("E.1", "E0"),
                sample.replace("54.99", "50"),
            ):
                with self.assertRaises(ValueError):
                    lab.arm_spares.verify_paths(invalid, dims)

    def test_next_excludes_all_transfers_but_keeps_sliced_jobs(self):
        report = self.root / "status.md"
        report.write_text(
            "\n".join(
                f"date | `{job.filename}` | hash | {event} | {job.printer} | - | - | - |"
                for job, event in zip(
                    lab.WAVES["base"] + lab.WAVES["forearm"],
                    ("Sent", "Restarted", "Sent", "Sliced", "Sent"),
                    strict=True,
                )
            )
        )
        with (
            patch.object(lab, "report", report),
            patch.object(lab, "engine", return_value=()),
            patch.object(lab, "prepare") as prep,
            patch("sys.argv", ["arm_lab", "--prepare", "next"]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            lab.main()
            self.assertEqual(prep.call_args.args[0], [lab.WAVES["forearm"][0]])

    def test_changed_stage(self):
        folder = self.root / "print"
        folder.mkdir()
        data = {}
        for plate in lab.PLATES:
            path = folder / f"{lab.plate_name(plate)}.stl"
            path.write_bytes(b"reviewed")
            data[plate] = {"stl_sha256": lab.digest(path)}
        (self.root / f"{lab.REV}-arm.json").write_text(
            json.dumps({"revision": lab.REV, "plates": data})
        )
        lab.reviewed_meshes(self.root)[lab.DECK].write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Mesh changed"):
            lab.reviewed_meshes(self.root)

    def test_clearance_checks_both_endpoints_and_upper_layers(self):
        self.assertFalse(lab.brim_conflict([WALL]))
        self.assertTrue(lab.brim_conflict([WALL, BRIM]))
        for bad in (
            [BRIM],
            [WALL, (2, 0.52, "Support", 216, 10, 214, 10)],
            [WALL, (1, 0.24, "Inner wall", 6, 18, 2, 18)],
        ):
            with self.assertRaises(ValueError):
                lab.brim_conflict(bad)

    def test_only_one_brim_retry(self):
        core = Mock()
        core.slice_model.return_value = {"success": True}
        parse = Mock(side_effect=[([WALL, BRIM], 1), ([WALL], 1)])
        with (
            patch.object(lab, "preflight") as verify,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            lab.slice_job(core, parse, self.deck, "mesh", self.root)
            self.assertEqual(
                [c.kwargs["brim_width"] for c in core.slice_model.call_args_list],
                [None, 2],
            )
            verify.assert_called_once()
            parse.side_effect = [([WALL, BRIM], 1)] * 2
            with self.assertRaisesRegex(ValueError, "limited brim"):
                lab.slice_job(core, parse, self.deck, "mesh", self.root)
            self.assertEqual(core.slice_model.call_count, 4)
            verify.assert_called_once()
        core.slice_model.return_value = {"success": False, "error": "slicer crashed"}
        with self.assertRaisesRegex(ValueError, "slicer crashed"):
            lab.slice_job(core, parse, self.deck, "mesh", self.root)
        self.assertEqual(core.slice_model.call_count, 5)

    def test_start_profile_drift(self):
        start = (
            "G28 ; home\nM420 S1 Z10\nG1 X2 Y10\nG1 X2 Y140 E10\n"
            "G1 X2.3 Y140\nG1 X2.3 Y10 E10\n;LAYER_CHANGE\nG1 X88 Y45"
        )
        lab.check_start(start)
        for changed in (
            start.replace("M420 S1", "M420 S0"),
            start.replace("X2.3", "X22"),
        ):
            with self.assertRaises(ValueError):
                lab.check_start(changed)

    def test_mismatched_digest(self):
        path = self.root / self.deck.filename
        path.write_bytes(b"changed")
        info = {
            "sha256": "stale",
            "walls": "2",
            "infill": "4%",
            "first_layer_mm": 0.24,
            "first_targets_c": {"tool": 240, "bed": 75},
            "material": "PETG",
        }
        with (
            patch.object(lab.shutil, "which", return_value="fake"),
            patch.object(lab.subprocess, "check_output", return_value=json.dumps(info)),
            self.assertRaisesRegex(ValueError, "Preflight mismatch"),
        ):
            lab.preflight(self.deck, path, 2)

    def test_rehearsal_is_private_and_prepare_records_only_sliced(self):
        job = lab.WAVES["wrist"][0]
        mesh = self.root / "test.stl"
        mesh.write_bytes(b"stl")

        def sliced(core, parse, job, mesh, work):
            path = work / job.filename
            path.write_bytes(b"job")
            (work / "preview.png").write_bytes(b"image")
            return path, {
                "previews": ["preview.png"],
                "sha256": lab.digest(path),
                "walls": "2",
                "infill": "4%",
                "supports": "off",
                "brim": "auto",
                "estimate": "1h",
                "filament_g": 2,
            }

        with (
            patch.object(lab, "BUILD", self.root),
            patch.object(lab, "reviewed_meshes", return_value={job.plate: mesh}),
            patch.object(lab, "slice_job", side_effect=sliced),
            patch.object(lab.subprocess, "run") as run,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            lab.prepare([job], None, None)
            run.assert_not_called()
            out = self.root / "lab"
            lab.prepare([job], None, None, out)
            run.assert_called_once_with(
                [
                    lab.sys.executable,
                    lab.ROOT / "tools/print_status.py",
                    "sliced",
                    out / job.filename,
                    "--fit",
                ],
                check=True,
            )
            self.assertEqual((out / job.filename).read_bytes(), b"job")
            run.reset_mock()
            lab.prepare([job], None, None, out, local=True)
            run.assert_called_once_with(
                [
                    lab.sys.executable,
                    lab.ROOT / "tools/print_status.py",
                    "--local",
                    "sliced",
                    out / job.filename,
                    "--fit",
                ],
                check=True,
            )
