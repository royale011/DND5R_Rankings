import unittest
from collections import Counter

from strength.adventure import lily_recheck as apply
from strength.adventure import lily_tricks as spell
from strength.adventure.captive_report import data


class Choices(unittest.TestCase):
    def test_rebuild(self):
        apply.verify()
        rows = data(apply.PUBLIC / "choices.csv")
        selected = [v for v in rows if int(v["add"])]
        self.assertEqual(
            Counter(v["cls"] for v in selected),
            {"Artificer": 7, "Cleric": 17, "Druid": 8},
        )
        self.assertEqual(sum(int(x["add"]) for x in rows), 144)
        self.assertTrue(
            all(not int(v["reported"]) and v["role"] != "build" for v in selected)
        )
        self.assertEqual(
            {k: len(v) for k, v in spell.PROFILES.items()},
            {"Cleric": 4, "Druid": 3, "Artificer": 2},
        )
        source, names = spell.rules()
        self.assertIn("Guidance", names)
        self.assertEqual(len(source), 64)

    def test_no_new_access_from_a_name(self):
        _, names = spell.rules()
        for k, t, granted, cls in (
            ("Warlock", "base", [], "Warlock"),
            ("build:any", "build", [], "Cleric"),
            ("Artificer", "base", ["Fire Bolt", "True Strike"], "Artificer"),
            ("Druid/Circle of the Stars/XPHB", "subclass", ["Guidance"], "Druid"),
            ("Artificer", "base", ["Unknown", "Guidance"], "Artificer"),
        ):
            self.assertIsNone(spell.consent(k, t, granted, names, cls))
        self.assertEqual(
            spell.consent(
                "Druid/Circle of the Moon/XPHB",
                "subclass",
                ["Starry Wisp"],
                names,
                "Druid",
            ),
            "Druid",
        )
        self.assertRaises(
            ValueError, spell.consent, "Wizard", "base", [], names, "Cleric"
        )

    def test_reconstruction(self):
        facts = {"open": [1, 1, 1, 1, 1], "safe": [0, 0, 0, 0, 1]}
        self.assertEqual(apply.count(facts, "lost"), 90)
        self.assertEqual(apply.count(facts, "equal"), 78)
        self.assertRaises(
            ValueError, apply.count, {"open": [0] * 4, "safe": [0] * 5}, "equal"
        )
        rows = data(apply.PUBLIC / "results.csv.gz")
        old = {}
        for q in rows:
            self.assertEqual(q["rankEligible"], "False")
            self.assertEqual(int(q["n"]), 4576 if int(q["wave"]) else 9152)
            k = q["identity"], q["variant"], q["wave"]
            self.assertEqual(
                old.setdefault(k, (q["safe"], q["open"])), (q["safe"], q["open"])
            )
            for p in ("lost", "equal"):
                gap = (int(q[p + "Known"]) - int(q[p + "Ref"])) / (48 * int(q["n"]))
                self.assertEqual(float(q[p + "Net"]), gap)
                self.assertLessEqual(float(q[p + "IfSealedLow"]), gap)
                self.assertGreaterEqual(float(q[p + "IfSealedHigh"]), gap)
