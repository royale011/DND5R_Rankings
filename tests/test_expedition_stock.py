"""Membership, gear and actions are independent gates for assigned NPC and partner careers."""

import json
import unittest
from collections import Counter
from pathlib import Path

from strength.adventure import expedition_report as report
from strength.adventure import expedition_road as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read
from strength.adventure.live_pilot import ROOT, sha


class Roles(unittest.TestCase):
    def test_warrior_does_not_inherit_the_other_speaking_requirements(self):
        f = "class/class-sidekick.json"
        for i in (2, 19):
            self.assertIn(
                "language", str(read(f, "/classFeature/" + str(i))["entries"])
            )
        self.assertNotIn("language", str(read(f, "/classFeature/31")["entries"]))
        self.assertIn("humanoid", str(read(f, "/classFeature/29")["entries"]))
        wolf = read("bestiary/bestiary-xmm.json", "/monster/479")
        self.assertEqual(
            (wolf["name"], wolf["type"], wolf.get("languages"), wolf.get("gear")),
            ("Wolf", "beast", None, None),
        )
        link = Path("武者协力者/README.md")
        review = ROOT / "Rankings" / link
        manifest = json.loads(
            (ROOT / "data/strength/formal-review-files.json").read_bytes()
        )
        self.assertEqual(sha(review.read_bytes()), manifest[link.as_posix()])
        self.assertNotIn("低CR、有语言能力", review.read_text())

    def test_resistance_and_payment(self):
        self.assertEqual(trial.rite_hit(trial.DANCER, "fire", 7), 3)
        self.assertEqual(trial.rite_hit(trial.G[0], "radiant", 7), 7)
        ledger = Counter(
            issued=6, used=2, rite=1, cost=7, hits=1, raw=5, reduced=3, rider=2
        )

        def check(value, order):
            return report.debit(
                trial.gear.BLOOD,
                "base:Blood Hunter/BH2022",
                order,
                6,
                [value[x] for x in trial.FIELDS],
            )

        self.assertEqual(check(ledger, "action")["cost"], 7)
        for bad in ({"cost": 0}, {"used": 7}, {"rider": 3, "reduced": 2}, {"punch": 1}):
            with self.assertRaises(ValueError):
                check(Counter({**ledger, **bad}), "action")
        with self.assertRaises(ValueError):
            check(ledger, "packed")
        with self.assertRaises(ValueError):
            trial.rite_hit("outside", "fire", 2)

    def test_full_source_selection(self):
        self.assertEqual(report.verify(), 612)
        rows = data(report.PUBLIC / "inventory.csv")
        self.assertEqual(len(rows), 165)
        self.assertEqual(sum(q["status"] == "priced" for q in rows), 93)
        self.assertEqual(
            len({q["identity"] for q in rows if q["status"] != "priced"}), 44
        )
        self.assertTrue(all(q["rankEligible"] == "False" for q in rows))
        groups = data(report.PUBLIC / "groups.csv")
        self.assertTrue(any(int(v["shortage"]) for v in groups))
        for t in groups:
            self.assertGreaterEqual(int(t["issued"]), int(t["used"]))
            self.assertEqual(
                int(t["n"]) * 3, sum(int(t[k]) for k in ("first", "dead", "unknown"))
            )
