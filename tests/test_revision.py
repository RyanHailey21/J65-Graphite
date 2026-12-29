from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from tools.revision import compare_recipe, print_events, validate_row, pack_cost, joint_metrics
from cad.drive import REVISION


class Traceability(unittest.TestCase):
    def test_local_selection(self):
        from tools.revision import affected_tests
        self.assertEqual(affected_tests(["docs/wiring/stage1.tex", "Controller/README.md"]), [])
        self.assertEqual(affected_tests(["Library/Arm/Prototypes/electronics.py",
                                        "tools/encoder.py", "tests/test_arc.py"]),
                         ["tests.test_arc", "tests.test_parts"])
        self.assertEqual(affected_tests(["AGENTS.md", "Controller/AGENTS.md", "cad/AGENTS.md",
                                         "Print/AGENTS.md", "Controller/Commissioning.md"]), [])
        self.assertEqual(affected_tests(["Controller/AGENTS.md", "Controller/bench.py"]), ["tests.test_bench"])
        self.assertEqual(affected_tests(["Controller/src/Stage4.h", "tests/homing.cpp", "tests/position.cpp"]),
                         ["tests.test_bench", "tests.test_controller"])
        for unknown in ("cad/drive.py", "check.py", "tests/test_deleted.py", "docs/wiring/script.py"):
            self.assertIsNone(affected_tests(["tools/arm_lab.py", unknown]))

    def test_synthetic_hold_screen(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tools.test_duty import screen
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            path = Path(tmp) / "synthetic.csv"
            data = "t_s,arm_m,force_N,uncertainty_Nm,faults,angle_deg,motor_C,seat_C,driver_C,ambient_C\n"
            data += "".join(f"{t},0.5,11,0.5,0,0,40,30,40,20\n" for t in range(0,3601,10))
            path.write_text(data)
            screen(path)
            for change, reason in [(data.replace(",11,", ",10,"), "torque"),
                                   (data.replace(",40,30,", ",65,30,"), "motor_C"),
                                   (data.split("3600,")[0], "short test")]:
                path.write_text(change)
                with self.assertRaisesRegex(ValueError, reason):
                    screen(path)

    def test_fixed_base_scope(self):
        from tools.printed_arm import layout, configure, fixed_commands, DECK
        data = layout()
        configure(data)
        commands = fixed_commands(data)
        self.assertEqual(commands[0]["params"]["name"], "GROUND")
        inserts = [c["params"] for c in commands[1:]]
        self.assertTrue(all(p["parent"] == "GROUND" for p in inserts))
        self.assertTrue({"J1", "J2", DECK, "Shoulder L", "Shoulder R"} <= {p["name"] for p in inserts})

    def test_joint_metrics(self):
        m = joint_metrics()
        self.assertEqual((m["cots_types"], m["cots_units"], m["printed_units"]), (12, 109, 21))
        self.assertEqual(m["fit_petg_g"], 149.89)

    def test_whole_packs(self):
        quote = dict(offer="kit", units_in_pack="4", pack_usd="3.50",
                     quoted_on="2026-12-15", source="fixture")
        parts = {"a": 5, "b": 3}
        rows = [dict(quote, file=k) for k in parts]
        self.assertIsNone(pack_cost(parts, rows[:1])["quoted_hardware_usd"])
        self.assertEqual(pack_cost(parts, rows)["quoted_hardware_usd"], "7.00")
        with self.assertRaises(ValueError):
            pack_cost(parts, rows + rows)

    def setUp(self):
        self.identity = "b" * 64
        self.row = dict(revision=REVISION, design_sha256=self.identity,
                        build=REVISION + "-01", date="2026-12-13", test="print",
                        result="pass", observation="fixture", evidence="a" * 64)

    def test_spacer_quantity(self):
        from cad.drive import PARTS
        line = "| date | J65-J-P12-x12.gcode | " + "a"*64 + " | Sliced | - | - | - | - |"
        self.assertEqual(print_events(line)[0]["parts"], ["P12"]*12)
        plate = dict(sha256="a"*64, event="Sent", status="Finished", parts=list(PARTS))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            validate_row(self.row, self.identity, [plate])
        plate["parts"].extend(["P12"]*11)
        validate_row(self.row, self.identity, [plate])

    def test_arc_only_plate_tracks_matching_upload(self):
        from tools.print_status import record

        with TemporaryDirectory() as folder:
            plate = Path(folder) / f"J65-{REVISION}-K1SE-A02-A03-x6.gcode"
            plate.write_text("; estimated printing time (normal mode) = 1h 2m\n"
                             "; total filament used [g] = 20.0\n", encoding="utf8")
            status = record("<!-- end print events -->\n", "sliced", plate, None, "now")
            status = record(status, "sent", plate, "K1 SE", "later")

        sliced, sent = print_events(status)
        self.assertEqual(sent["parts"], ["A02"] + ["A03"] * 6)
        self.assertEqual(sent["event"], "Sent")
        self.assertEqual(sent["sha256"], sliced["sha256"])
        self.assertEqual(sent["filament"], "20.0 g")

    def test_arc_parts_do_not_substitute_for_actuator_parts(self):
        from tools.parts import print_quantities

        quantities = print_quantities()
        parts = [part for part, quantity in quantities.items() for _ in range(quantity)]
        plate = dict(sha256="a" * 64, event="Sent", status="Finished",
                     parts=["A01", "A02"] + ["A03"] * 12 + parts)
        validate_row(self.row, self.identity, [plate])
        plate["parts"].remove("P04")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            validate_row(self.row, self.identity, [plate])

    def test_stale_record(self):
        with self.assertRaisesRegex(ValueError, "different design"):
            validate_row(self.row, "other", [])

    def test_incomplete_print(self):
        plate = dict(sha256="a" * 64, event="Sent", status="Finished", parts=["P01"])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            validate_row(self.row, self.identity, [plate])
        plate["status"] = "Stopped"
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            validate_row(self.row, self.identity, [plate])

    def test_unmatched_transfer(self):
        with self.assertRaisesRegex(ValueError, "matching slice"):
            print_events("| 2026 | P01.gcode | " + "a" * 64 + " | Sent | K2 | - | - | - |")

    def test_raw_file_boundary(self):
        self.row.update(test="fit", evidence="cad/J65.json")
        with self.assertRaisesRegex(ValueError, "raw evidence"):
            validate_row(self.row, self.identity, [])

    def test_unknown_part(self):
        for part in ("P05", "A04"):
            with self.subTest(part=part), self.assertRaisesRegex(ValueError, "ARC A numbers"):
                print_events(f"| 2026 | {part}.gcode | " + "a" * 64 + " | Sliced | - | - | - | - |")

    def test_retry_is_preserved(self):
        from tools.print_status import update
        key = "a" * 64
        row = f"| 2026 | `P01.gcode` | {key} | Restarted | K2 | - | - | Finished (visual inspection) |\n"
        self.assertEqual(update(row, "K2 Operational - - 100% P01.gcode", "now"), (row, set()))

    def test_math_library_roundoff(self):
        compare_recipe({"point": [0.1 + 0.2]}, {"point": [0.3]})
        for changed in (0.30000001, "0.3", 0, False):
            with self.assertRaisesRegex(ValueError, "point"):
                compare_recipe({"point": [changed]}, {"point": [0.3]})
