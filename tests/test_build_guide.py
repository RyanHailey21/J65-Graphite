"""Recipe and illustration checks run without a desktop, Typst or a CAD engine."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import build_guide as guide


def assembly():
    tree = {
        "components": [
            {"id": 0, "children": [1, 2], "bodies": [], "occurrences": []},
            {
                "id": 10,
                "name": "Rail",
                "children": [],
                "bodies": ["Plate"],
                "occurrences": [{"id": 1, "name": "Rail:1"}],
            },
            {
                "id": 20,
                "name": "End",
                "children": [3, 4],
                "bodies": [],
                "occurrences": [{"id": 2, "name": "End:1"}],
            },
            {
                "id": 30,
                "name": "Bolt",
                "children": [],
                "bodies": ["Screw"],
                "occurrences": [
                    {"id": 3, "name": "Bolt:1"},
                    {"id": 4, "name": "Bolt:2"},
                ],
            },
        ]
    }
    return (
        tree,
        {"links": []},
        {"rows": [{"components": [10], "count": 1}, {"components": [30], "count": 2}]},
    )


def recipe():
    return {
        "catalog": [
            ["Rail", "Printed", "PETG"],
            ["Bolt", "Off-the-shelf", "M4 × 12 socket cap"],
        ],
        "steps": [
            {
                "id": "start",
                "add": [["Rail", 1, "Rail"]],
                "do": "Fit",
                "check": "Flush",
            },
            {
                "id": "fasten",
                "show": ["start.A"],
                "add": [["End/Bolt", 2, "Bolt", [0, 0, 10]]],
                "do": "Seat",
                "check": "Free",
            },
        ],
    }


class BuildGuideTests(unittest.TestCase):
    def test_planetary_sequence_and_hardware(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML required for guide builds")
        from tools.planetary_guide import combine

        spec = combine(*(yaml.safe_load((guide.ASSETS / file).read_bytes())
                         for file in ("planetary.yaml", "arm.yaml")))
        steps = spec["reducer"]["steps"] + spec["steps"]
        guide.validate_sections(steps)
        ids = [s["id"] for s in steps]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids[5], "deck")
        self.assertEqual(ids[13], "retain")
        self.assertLess(ids.index("sockets"), ids.index("engage"))
        self.assertLess(ids.index("retain"), ids.index("foot"))
        from tools.arm_hardware import J1_WASHER, J2_WASHER
        self.assertEqual(steps[13]["add"][0][0], "UPPER/" + J1_WASHER)
        self.assertEqual(steps[13]["add"][2][0], "CRANK/" + J2_WASHER)
        routes = {row[0]: row[1] for row in spec["catalog"]}
        self.assertEqual((routes[J1_WASHER], routes[J2_WASHER]), ("Custom", "Off-the-shelf"))
        self.assertNotIn("Spacer_G1", str(spec["steps"]))
        self.assertEqual([row[1] for row in steps[10]["add"]], [2, 2, 2, 2])
        self.assertEqual(steps[10]["add"][2][0], "UPPER/M3x8 button head")
        self.assertTrue(steps[10]["add"][3][0].startswith("UPPER/M3x6 button head@"))
        self.assertEqual(ids[-1], "jaws")

    def test_compound_stock_and_built_groups(self):
        data = recipe()
        data["steps"].append(dict(id="join", move=[
            [["start.A", "fasten.A"], "Frame", "Ready", [0, 0, 8]]],
            do="Seat", check="Flush"))
        pages = guide.plan(data, assembly())
        self.assertEqual(len(pages[2]["items"][0]["parts"]), 3)
        pages[1]["items"][0]["units"] = 52
        pages[1]["repeat"] = 2
        self.assertEqual(guide.hardware(pages, start=3),
                         [dict(qty=104, spec="M4 × 12 socket cap", steps="4")])

    def test_production_recipe(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML required in CI and for guide builds")
        from tools import printed_arm as arm

        data = arm.layout()
        arm.configure(data)
        rows = []
        for cmd in arm.prototype_commands(data):
            if cmd["command"] == "component.insert_design":
                p = cmd["params"]
                name = p["name"]
                rows.append(dict(name=f"{p['parent']}/{name}", occurrence=name,
                                 path=[len(rows)], definition=name, bodies=[],
                                 origin=tuple(p.get("translate", (0, 0, 0)))))
        recipe = yaml.safe_load((guide.ASSETS / "arm.yaml").read_text(encoding="utf-8"))
        self.assertEqual(recipe["edition"], arm.REV)
        pages = self.check_drive(recipe, rows, yaml)
        self.assertEqual(len(pages), 27)
        for page in pages:
            self.assertTrue(page["title"].strip() and page["section"].strip())
        for path in ("book.typ", "reader.html"):
            self.assertTrue((guide.ASSETS / path).read_text(encoding="utf-8").strip())


    def check_drive(self, recipe, arm_rows, yaml):
        from collections import Counter
        from tools.parts import placements

        rows, counts = [], Counter()
        for index, part in enumerate(placements()):
            name, parent = part["name"], part["parent"]
            counts[name] += 1
            rows.append(dict(name=f"{parent.split(' - ')[1]}/{parent}/{name}",
                             occurrence=f"{name}:{counts[name]}", path=[index],
                             origin=tuple(part["translate"]), definition=name,
                             source=part["path"], bodies=[name]))
        drive = yaml.safe_load((guide.ASSETS / recipe["drive"]["recipe"]).read_bytes())
        units = guide.drive_inventory(rows)
        self.assertEqual(len(units), 109 + 21)
        nested = [dict(p, name=module + "/" + p["name"], path=[i, *p["path"]])
                  for i, module in enumerate(recipe["modules"]) for p in rows]
        carriers = [p for p in nested if "-P09-" in p["name"]]
        with patch.object(guide, "inventory", side_effect=[arm_rows.copy(), nested, nested]):
            pages = guide.plan(recipe, None)
            steps = guide.plan_drive(recipe, drive, units, pages)
            book = guide.insert_drive(pages, recipe, None, steps)
        ids = [p["id"] for p in book]
        self.assertEqual(len(book), 41)
        watched = []
        cards = guide.setup_cards(recipe, guide.ASSETS / "arm.yaml", book, watched.extend)
        self.assertEqual([p["id"] for p in cards], ["mks", "mks-encoder"])
        self.assertEqual([p.name for p in watched], ["mks-install.pdf", "stage2.pdf"])
        all_stock = guide.hardware(book, cards)
        self.assertEqual([(row["qty"], row["steps"]) for row in all_stock
                          if row["spec"].startswith("MKS Dual FOC")], [(1, "42")])
        self.assertEqual([(row["qty"], row["steps"]) for row in all_stock
                          if row["spec"].startswith("Female-to-female")], [(4, "43")])
        self.assertEqual([r for r in all_stock if r["steps"] not in ("42", "43")],
                         guide.hardware(book))
        order = ["lower", "eccentric", "track", "carrier", "outputs", "secure", "close", "frames"]
        self.assertEqual([i for i in ids if i in order], order)
        loose = book[ids.index("outputs")]["context"]
        self.assertEqual([p for p in loose if "-P09-" in p["name"]], carriers)
        self.assertEqual(sum("Bearing-6005-" in p["name"] for p in loose), 8)
        stock = guide.hardware(book)
        self.assertEqual(sum(row["qty"] for row in stock), 340)
        self.assertEqual(len(stock), 43)
        self.assertEqual(next(r["steps"] for r in stock if r["spec"] == "M3 × 40 socket head"), "6, 16")
        self.assertEqual(next(r["steps"] for r in stock if r["spec"].startswith("6005ZZ")), "5, 8, 12")
        self.assertEqual(len(book[ids.index("close")]["items"]), 1)
        self.assertEqual(len(book[ids.index("frames")]["items"]), 5)
        self.assertEqual(len(book[ids.index("frames")]["context"]), 4)
        self.assertNotIn("as step 1", book[ids.index("pitch")]["do"])
        totals = {row["spec"].split(" · ")[0]: row["qty"] for row in stock}
        self.assertEqual(totals["6005ZZ"], 8)
        self.assertEqual(totals["Ø3 × 25 steel dowel"], 122)
        self.assertEqual(totals["M3 × 40 socket head"], 18)
        self.assertEqual(totals["M3 × 6 socket head"], 16)
        _, commands, _colors, _view = guide.scene(book[ids.index("carrier")], "drive", True)
        self.assertEqual(len(commands[1]["params"]["moves"]), 4)
        with self.assertRaisesRegex(ValueError, "Unmatched halves"):
            guide.drive_inventory(rows[:-1])
        rows[-1]["origin"] = (1e-15, 0, 62)
        self.assertEqual(len(guide.drive_inventory(rows)), 130)
        rows[-1]["origin"] = (0.01, 0, 62)
        with self.assertRaisesRegex(ValueError, "Unmatched halves"):
            guide.drive_inventory(rows)
        with self.assertRaisesRegex(ValueError, "noncontiguous section"):
            guide.validate_sections([book[0], book[-1], book[1]])
        recipe["steps"][-1]["id"] = recipe["steps"][0]["id"]
        with patch.object(guide, "inventory", side_effect=[arm_rows.copy(), nested]):
            with self.assertRaisesRegex(ValueError, "duplicate step"):
                guide.plan(recipe, None)
        return pages

    def test_setup_card_checks(self):
        path = guide.ASSETS / "arm.yaml"
        self.assertEqual(guide.setup_cards({}, path, []), [])
        card = dict(id="meter", title="Test", section="Bench", pdf="bad.pdf")
        with self.assertRaisesRegex(ValueError, "Missing setup PDF"):
            guide.setup_cards(dict(cards=[card]), path, [])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            guide.setup_cards(dict(cards=[card]), path, [dict(id="meter")])
        card.update(pdf="../wiring/stage2.pdf", stock=[["Wire", 0, "Jumper", ""]])
        with self.assertRaisesRegex(ValueError, "Invalid stock"):
            guide.setup_cards(dict(cards=[card]), path, [])

    def test_catalog_separates_prints_and_combines_stock_across_steps(self):
        spec = recipe()
        spec["steps"][1]["add"] = [["End/Bolt@Bolt:1", 1, "Retainer"]]
        spec["steps"].append(
            dict(spec["steps"][1], id="last", add=[["End/Bolt@Bolt:2", 1, "Pivot"]])
        )
        pages = guide.plan(spec, assembly())
        self.assertEqual(pages[0]["items"][0]["route"], "Printed")
        self.assertEqual(
            guide.hardware(pages),
            [{"spec": "M4 × 12 socket cap", "qty": 2, "steps": "2, 3"}],
        )

    def test_incomplete_or_stale_catalog_is_rejected(self):
        for edit, reason in [
            (lambda c: c.pop(), "Missing catalog"),
            (lambda c: c.append(c[0]), "duplicate catalog"),
            (lambda c: c.append(["Spare", "Printed", "PETG"]), "Unused catalog"),
            (lambda c: c[0].__setitem__(1, "Unknown"), "Invalid"),
            (lambda c: c[1].__setitem__(2, " "), "Invalid"),
            (lambda c: c[0].__setitem__(1, "Kit"), "kit designation"),
        ]:
            r = recipe()
            edit(r["catalog"])
            with self.assertRaisesRegex(ValueError, reason):
                guide.plan(r, assembly())

    def test_counts_reused_placements_and_preserves_context(self):
        p = guide.plan(recipe(), assembly())[1]
        self.assertEqual(
            [part["path"] for part in p["items"][0]["parts"]], [[2, 3], [2, 4]]
        )
        _, commands, colors, _ = guide.scene(p, None, True)
        self.assertEqual(colors, {"Plate": guide.CONTEXT, "Screw": guide.NEW})
        self.assertEqual(commands[0]["params"]["paths"], [[1], [2, 3], [2, 4]])
        self.assertEqual(
            [m["occurrence"] for m in commands[1]["params"]["moves"]], [3, 4]
        )
        self.assertEqual(len(guide.scene(p, None, False)[1]), 1)

    def test_fold_prebuilt_assembly(self):
        self.assertEqual(
            [p["name"] for p in guide.inventory(assembly(), ["End"])], ["Rail", "End"]
        )

    def test_split_reused_component_and_reject_ambiguous_highlights(self):
        spec = recipe()
        spec["steps"][1]["add"] = [["End/Bolt@Bolt:1", 1, "First bolt"]]
        spec["steps"].append(
            dict(
                spec["steps"][1], id="other", add=[["End/Bolt@Bolt:2", 1, "Other bolt"]]
            )
        )
        pages = guide.plan(spec, assembly())
        self.assertEqual(pages[-1]["items"][0]["parts"][0]["path"], [2, 4])
        spec["steps"][-1]["show"] = ["fasten"]
        with self.assertRaisesRegex(ValueError, "false highlights"):
            guide.plan(spec, assembly())

    def test_missing_duplicate_wrong_count_and_forward_ref(self):
        for edit, reason in [
            (lambda r: r["steps"].pop(), "Unassigned"),
            (
                lambda r: r["steps"][1]["add"].append(["Rail", 1, "Again"]),
                "already used",
            ),
            (
                lambda r: r["steps"][1].update(add=[["End/Bolt", 1, "Bolt"]]),
                "expected 1",
            ),
            (lambda r: r["steps"][0].update(show=["fasten"]), "forward"),
            (lambda r: r["steps"][1].update(show=["start.Z"]), "unknown row"),
        ]:
            r = recipe()
            edit(r)
            with self.assertRaisesRegex(ValueError, reason):
                guide.plan(r, assembly())

    def test_leader_uses_full_visible_path_and_rejects_hidden_parts(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "test.png").write_bytes(b"test")
            shot = {"box": [100, 100, 1100, 600], "file": "test.png"}
            items = guide.plan(recipe(), assembly())[1]["items"]
            bad = {"occurrence": [1, 3], "pixel": [110, 160]}
            good = {"occurrence": [2, 3], "pixel": [1080, 410]}
            with self.assertRaisesRegex(ValueError, "visible label"):
                guide.drawing(root, shot, 532, 315, items, [bad])
            svg, labels = guide.drawing(root, shot, 532, 315, items, [bad, good])
            self.assertIn("polyline", svg)
            self.assertEqual(labels[0]["x"], 518)

    def test_changed_link_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "assembly.json").write_text(
                '[{},{"links":[{"path":"bolt.sc","found":true,"changed":true}]},{}]'
            )
            with (
                patch.object(guide, "invoke"),
                self.assertRaisesRegex(ValueError, "bolt.sc"),
            ):
                guide.inspect("test.sc", root)

    def test_cache_key_changes_with_displacement(self):
        page = guide.plan(recipe(), assembly())[1]
        first = guide.key(guide.scene(page, "arm", True))
        page["items"][0]["shift"][2] += 10
        self.assertNotEqual(first, guide.key(guide.scene(page, "arm", True)))

    def test_watch_rebuilds_when_an_input_changes_during_first_build(self):
        for edit_link in (False, True):
            with (
                self.subTest(edit_link=edit_link),
                tempfile.TemporaryDirectory() as folder,
            ):
                model = Path(folder) / "arm.sc"
                model.write_bytes(b"initial")
                linked = model.with_name("plate.sc")
                linked.write_bytes(b"initial")
                edited = linked if edit_link else model
                runs = []

                def run_build(watch_links, linked=linked, edited=edited, runs=runs):
                    watch_links([linked])
                    runs.append(edited.read_bytes())
                    if len(runs) == 1:
                        edited.write_bytes(b"saved during build")
                    else:
                        raise KeyboardInterrupt

                with patch.object(
                    guide.time, "sleep", side_effect=[None, KeyboardInterrupt]
                ):
                    guide.watch_build(run_build, [model])
                self.assertEqual(runs, [b"initial", b"saved during build"])
