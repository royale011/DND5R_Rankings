from collections import Counter
from unittest import TestCase

from strength.adventure import monster_editions as mm
from strength.adventure import pangil_exit as exit_stage
from strength.adventure.captive_report import data


class Editions(TestCase):
    def test_explicit_scope(self):
        self.assertEqual(len(mm.conversions()), 65)
        self.assertEqual(mm.match("Lizard Queen"), ("appendix", "lizardfolk sovereign"))
        self.assertEqual(
            mm.match("Faerie Dragon (Violet)"), ("appendix", "faerie dragon adult")
        )
        self.assertEqual(
            mm.match("Faerie Dragon (Orange)"), ("appendix", "faerie dragon youth")
        )
        self.assertEqual(mm.match("Bugbear Chief"), ("review", None))
        self.assertEqual(
            mm.names(
                [
                    "{@creature guard||guards}",
                    "{@creature Guard|MM}",
                    "{@creature Guard|XMM}",
                    "{@creature Guard|TEST}",
                ]
            ),
            {("guard", "MM"), ("guard", "XMM"), ("guard", "TEST")},
        )
        for name in ("Trobriand", "Bugbear Chief", "Swarm of Spiders"):
            self.assertRaises(
                ValueError, mm.ordinary, name, "XMM", source="MM", variant=False
            )
        for source, edition, special in (
            ("XMM", "MM", False),
            ("MM", "XMM", True),
            ("WDMM", "XMM", False),
            ("MM", "5e", False),
        ):
            self.assertRaises(
                ValueError,
                mm.ordinary,
                "Archmage",
                edition,
                source=source,
                variant=special,
            )

    def test_register(self):
        mm.build()
        records = data(mm.PUBLIC / "chapters.csv")
        self.assertEqual(len(records), 53)
        self.assertEqual(len({x["chapter"] for x in records}), 47)
        self.assertEqual(sum(int(x["old"]) > 0 for x in records), 43)
        self.assertEqual(sum(int(x["old"]) for x in records), 700)
        for t in records:
            self.assertEqual(
                int(t["old"]), sum(int(t[k]) for k in ("same", "appendix", "manual"))
            )
        self.assertEqual(
            Counter(t["kind"] for t in data(mm.PUBLIC / "matches.csv")),
            {"same": 245, "appendix": 42, "review": 4},
        )

    def test_no_unearned_impact(self):
        for name in ("Noble", "Guard", "Gargoyle", "Chasme"):
            current, old = [
                mm.ordinary(name, b, source="MM", variant=False) for b in mm.BOOKS
            ]
            self.assertEqual(current["wis"], old["wis"])
            self.assertEqual(
                current.get("save", {}).get("wis"), old.get("save", {}).get("wis")
            )
            if name in ("Gargoyle", "Chasme"):
                for actor in (current, old):
                    self.assertNotIn("charmed", actor.get("conditionImmune", []))
        for name, new, old in (
            ("Chasme", 5, 2),
            ("Veteran", 3, 1),
            ("Gargoyle", 2, 0),
            ("Iron Golem", 9, -1),
        ):
            self.assertEqual(
                [
                    mm.modifier(mm.ordinary(name, b, source="MM", variant=False))
                    for b in mm.BOOKS
                ],
                [new, old],
            )

    def test_only_hunters_move(self):
        self.assertEqual(exit_stage.SOURCE.veteran("XMM"), 3)
        self.assertEqual(exit_stage.SOURCE.veteran("MM"), 1)
        tally = Counter()
        for seed in exit_stage.SOURCE.SEEDS[:64]:
            current, result = exit_stage.trace("square", seed, "none", "split")
            legacy, orig = exit_stage.trace(
                "square", seed, "none", "split", edition="MM"
            )
            self.assertEqual(
                [i for i in current.order if i != 4],
                [i for i in legacy.order if i != 4],
            )
            self.assertLessEqual(current.order.index(4), legacy.order.index(4))
            if current.order == legacy.order:
                self.assertEqual(result, orig)
            else:
                tally["moved"] += 1
        self.assertGreater(tally["moved"], 0)

    def test_net_not_raw(self):
        from strength.adventure import edition_changes as shifts

        shifts.build()
        effects = shifts.data(shifts.PUBLIC / "pairs.csv.gz")
        one = [
            t
            for t in effects
            if t["scope"].startswith("pangil/MM-to-XMM/square/") and t["batch"] == "2"
        ]
        self.assertEqual(len(one), 240)
        self.assertEqual(sum(t["known"].startswith("opposite") for t in one), 66)
        self.assertTrue(all(t["bounds"] == "open" for t in one))
        self.assertTrue(all(t["reversed"] == "False" for t in one))

    def test_legacy(self):
        d = exit_stage.PUBLIC
        for path, verified in (
            (
                d / "flight-2014.csv",
                "947c1219e7d6a9d6aea41d2ee986556831f8294c20b4292de07c568d10bdd315",
            ),
            (
                exit_stage.SOURCE.PUBLIC / "hunters-2014.csv",
                "430919c1c7675cff4d903e9b1af8822fbcd769eec917916d0c45ac82b55d08ba",
            ),
        ):
            self.assertEqual(mm.sha(path.read_bytes()), verified)
        for file in ("flight.csv", "flight-2014.csv"):
            for t in data(d / file):
                self.assertEqual(
                    int(t["n"]), sum(int(t[k]) for k in ("settled", "unknown", "dead"))
                )
                self.assertLessEqual(int(t["settled"]), int(t["cleared"]))
                self.assertEqual(t["rankEligible"], "False")
