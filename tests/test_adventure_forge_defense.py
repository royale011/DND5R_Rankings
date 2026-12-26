"""Theurgy maps a conditional benefit, not the Cleric's training and starting gear."""

import copy
import unittest
from types import SimpleNamespace

from strength.adventure import forge_defense as plan
from strength.adventure import forge_profiles as cards
from strength.adventure import forge_results as output
from strength.adventure.captive_report import data


class Defense(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = cards.inputs.produce(cards.KEY, 13)

    def test_two_costs_and_the_source_are_separate(self):
        raw = copy.deepcopy(self.source)
        fresh = cards.revise(raw)
        self.assertEqual(raw, self.source)
        self.assertNotEqual(fresh["input_edition"], raw["input_edition"])
        self.assertFalse(fresh["rankEligible"])
        for p, record, link in zip(
            (q for v in fresh["profiles"] for q in v["alternatives"]),
            fresh["defenses"],
            fresh["book_evidence"],
            strict=True,
        ):
            self.assertEqual(p["ac"], 10 + p["stat"][1])
            self.assertEqual(record["sourceAC"], 22)
            self.assertEqual(record["spellAC"], p["ac"] + 3)
            self.assertTrue(record["requiresPayment"])
            self.assertEqual(link["profile_sha256"], record["profile"])
            self.assertEqual(
                link["profile_sha256"], cards.sha(cards.inputs.packed(p).encode())
            )

    def test_change_of_equipment_or_preparation_requires_new_verification(self):
        p = self.source["profiles"][0]["alternatives"][0]
        with self.assertRaises(ValueError):
            cards.check_ac(p | {"known": []}, paid=True)
        with self.assertRaises(ValueError):
            cards.check_ac(p | {"gear": ["plate"]})
        with self.assertRaises(ValueError):
            cards.check_ac(p | {"publication": p["publication"] | {"feat": "new"}})
        self.assertEqual(
            cards.check_ac(p | {"gear": ["cloak", "ring"]}), cards.check_ac(p) + 2
        )
        bad = copy.deepcopy(self.source)
        bad["profiles"][0]["alternatives"][0]["ac"] += 1
        with self.assertRaises(ValueError):
            cards.revise(bad)

    def test_revival_does_not_restore_yesterdays_blessing(self):
        life = SimpleNamespace(dead=False)
        party = SimpleNamespace(party=[SimpleNamespace(life=life)])
        self.assertTrue(plan.apply_bonus(party, 0, 1))
        self.assertFalse(plan.apply_bonus(party, 0, -1))
        life.dead = True
        self.assertFalse(plan.apply_bonus(party, 0, 1))
        party.forge_ended = True
        life.dead = False
        self.assertFalse(plan.apply_bonus(party, 0, 1))

    def test_rescue_and_later_outcomes_are_paired(self):
        self.assertEqual(output.verify(), 5720)
        growth = data(output.PUBLIC / "growth.csv")
        self.assertEqual(len(growth), 320)
        self.assertEqual(sum(int(x["options"]) for x in growth), 3712)
        self.assertEqual(sum(int(x["changed"]) for x in growth), 3328)
        for row in growth:
            self.assertEqual(bool(int(row["changed"])), int(row["level"]) >= 6)
        rows = {
            r["arm"]: r
            for r in data(output.PUBLIC / "outcomes.csv")
            if r["batch"] == "all" and r["grid"] == "square"
        }
        self.assertEqual(set(rows), set(plan.ARMS))
        self.assertEqual(
            [int(rows[k]["first"]) for k in plan.ARMS], [524, 329, 372, 372, 371]
        )
        self.assertEqual(int(rows["ally"]["protected"]), 532)
        self.assertEqual(int(rows["ally"]["spell"]), 572)
        self.assertGreater(int(rows["ally"]["expired"]), 0)
        self.assertEqual(int(rows["unarmored"]["spell"]), 0)
        self.assertTrue(
            all(int(m["lower12"]) < 0 < int(m["upper12"]) for m in rows.values())
        )
