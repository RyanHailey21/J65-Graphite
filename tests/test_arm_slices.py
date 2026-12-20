"""Exercise the arm print plan without the desktop or a slicer in CI."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from Library.Arm.Prototypes.plates import FORKS, PLATES, WRIST, plate_name, support_mode
from tools import arm_slices as arm


class ArmSlices(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.profile = arm.settings(arm.FIT.read_text())
        self.profile.update(
            printer_model="ENDER3S1PRO",
            nozzle_diameter="0.4",
            filament_type="PETG",
            filament_density="1.27",
            filament_diameter="1.75",
            bed_shape="5x0,215x0,215x220,5x220",
            use_relative_e_distances="1",
        )

    def test_plan(self):
        self.assertEqual(len(set(PLATES)), 7)
        self.assertEqual([p for p in PLATES if support_mode(p) == "off"], [FORKS])
        self.assertTrue(set(WRIST).issubset(PLATES))
        with self.assertRaises(ValueError):
            arm.support_mode("unassigned")

    def test_extrusions(self):
        path = self.root / "fit.gcode"
        text = (
            "G28 ; home\nM420 S1 Z10\n;TYPE:Support material\nG1 X4 E1\n"
            "G1 X3 E-1\nG1 E5\n;TYPE:Support material interface\nG1 Y2 E9\n"
            ";TYPE:Perimeter\nG1 X3 E20\n; filament used [g] = 1.2\n"
            "; estimated printing time (normal mode) = 1h 5m 2s\n; prusaslicer_config = begin\n"
        )

        def write():
            path.write_text(
                text
                + "".join(f"; {k} = {v}\n" for k, v in self.profile.items())
                + "; prusaslicer_config = end\n"
            )

        write()
        result = arm.measure(path, self.profile)
        self.assertEqual(result["seconds"], 3902)
        self.assertEqual(result["support_g"], 0.031)
        self.profile["support_material"] = "0"
        with self.assertRaisesRegex(ValueError, "support_material"):
            arm.measure(path, self.profile)
        write()
        with self.assertRaisesRegex(ValueError, "support extrusion"):
            arm.measure(path, self.profile)

    def test_project_cache_and_package(self):
        folder = self.root / "print"
        folder.mkdir()
        for plate in WRIST:
            (folder / (plate_name(plate) + ".stl")).write_bytes(b"mesh")

        def export(cmd, **kwargs):
            out = Path(cmd[cmd.index("-o") + 1])
            if "--export-3mf" in cmd:
                with zipfile.ZipFile(out, "w") as z:
                    z.writestr("3D/3dmodel.model", b"model")
            else:
                out.write_bytes(b"slice")

        def build():
            arm.prepare(self.root, WRIST, Path(__file__))

        with (
            patch.object(arm, "profile", return_value=("test", self.profile)),
            patch.object(arm.subprocess, "run", side_effect=export) as run,
            patch.object(
                arm,
                "measure",
                return_value={"filament_g": 2, "support_g": 0, "seconds": 12},
            ),
            patch("builtins.print"),
        ):
            build()
            self.assertEqual(run.call_count, 4)
            build()
            self.assertEqual(run.call_count, 4)
            for plate in WRIST:
                with zipfile.ZipFile(folder / (plate_name(plate) + ".3mf")) as z:
                    cfg = arm.settings(z.read(arm.CONFIG).decode())
                    self.assertEqual(
                        cfg["support_material"], "0" if plate == FORKS else "1"
                    )
            with zipfile.ZipFile(next(self.root.glob("*.zip"))) as z:
                self.assertEqual(
                    sorted(Path(n).suffix for n in z.namelist()),
                    [".3mf", ".3mf", ".json", ".stl", ".stl"],
                )
            (folder / (plate_name(FORKS) + ".stl")).write_bytes(b"changed")
            build()
            self.assertEqual(run.call_count, 6)
            (folder / (plate_name(FORKS) + ".gcode")).write_bytes(b"tampered")
            build()
            self.assertEqual(run.call_count, 8)
            self.profile["fill_density"] = "5%"
            build()
            self.assertEqual(run.call_count, 12)
