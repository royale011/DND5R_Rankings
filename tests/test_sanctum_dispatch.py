"""Actual people at the portal. Contact and duration never imply a whole party."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import grid_policy, sanctum_routes
from strength.adventure import sanctum_dispatch as d
from strength.adventure import sanctum_split as split
from strength.adventure.captive_report import data


class Dispatch(unittest.TestCase):
    def crew(self):
        return sanctum_routes.card(7, -1, "square")["crew"]

    def test_real_holder(self):
        issue = d.Supply("DMG", 673, "Rogue", True, True, True)
        self.assertRaises(ValueError, issue.spend, "Wizard")
        self.assertRaises(ValueError, issue.spend("Rogue").spend, "Rogue")
        self.assertRaises(ValueError, replace(issue, index=1677).spend, "Rogue")
        self.assertFalse(
            replace(issue, index=1678, edition="XDMG").spend("Rogue").unspent
        )
        for tag in ("consumption_allowed", "unspent", "chosen"):
            self.assertRaises(ValueError, replace(issue, **{tag: False}).spend, "Rogue")

    def test_before_2d4(self):
        self.assertEqual(split.life("dust", 119), 16)
        self.assertEqual(split.life("dust", 120), 15)
        self.assertEqual(split.life("dust", 239), 13)
        self.assertEqual(split.life("dust", 240), 10)
        self.assertEqual(split.life("dust", 479), 1)
        self.assertEqual(split.life("dust", 480), 0)
        self.assertEqual(split.life("spell", 480), 16)
        self.assertRaises(ValueError, split.life, "unknown", 1)

    def test_wizard_stays_with_the_expedition(self):
        people = self.crew()
        people[2].update(hp=0, stable=True)
        duo, left, _mat, rank, _cost = d.roster(people, "pair")
        self.assertEqual(
            ([p["id"] for p in duo], left, rank), (["Rogue", "Wizard"], ["Fighter"], 3)
        )
        people[3]["slots"][2] = 0
        self.assertEqual(d.roster(people, "pair")[3], 4)
        people[0].update(hp=0, dead=True)
        self.assertEqual(d.roster(people, "pair"), "need-carer")
        self.assertEqual(d.roster(people, "solo")[1], ["Rogue"])
        people[3].update(hp=0, stable=True)
        self.assertEqual(d.roster(people, "dust"), "need-carer")
        people[3].update(stable=False)
        self.assertEqual(d.roster(people, "solo"), "unsafe")

    def test_identical_powder_and_collection_cost(self):
        start = sanctum_routes.card(7, 3, "square")
        key = [7, "printed", "retire", 3, "theft"]
        early = d.prepare("square", key, start, "dust-all")
        late = d.prepare("square", key, start, "dust-all-late")
        self.assertEqual(early["at"], late["at"])
        self.assertEqual(early["consumed"], late["consumed"])
        self.assertFalse(early["consumed"]["unspent"])
        self.assertEqual(len(early["party"]), 4)
        self.assertTrue(late["late"])
        self.assertFalse(early["late"])
        self.assertEqual(d.roster(start["crew"], "pair"), "no-awake-mage")

    def test_result_and_mutations(self):
        info = split.audit()
        self.assertEqual(info["grid"], {"primary": "square", "quarantined": {}})
        records = json.loads((d.PUBLIC / "samples.json").read_bytes())
        q, r = next(
            (q, r) for k, why, rule, q, r in records if rule == "pair" and "passes" in r
        )
        split.geometry(q["mode"], None, (q, r))
        copy = deepcopy(r)
        copy["debit"][0] += 1
        self.assertRaises(ValueError, split.verify_plan, q, copy)
        copy = deepcopy(r)
        copy["front"][2] += 5
        self.assertRaises(
            grid_policy.RangeConflict, split.geometry, q["mode"], None, (q, copy)
        )
        for v in data(d.PUBLIC / "parts.csv"):
            self.assertLessEqual(F(v["protected"]), F(v["screened"]))
            self.assertLessEqual(F(v["screened"]), 1)
            self.assertEqual(80 * int(v["eligible"]), int(v["denominator"]))
            if v["option"].startswith("dust"):
                self.assertEqual(v["paidDose"], v["tried"])
        for v in data(d.PUBLIC / "conditional.csv"):
            self.assertLessEqual(F(v["minIfUsed"]), F(v["maxIfUsed"]))
            self.assertEqual(v["rankEligible"], "False")


if __name__ == "__main__":
    unittest.main()
