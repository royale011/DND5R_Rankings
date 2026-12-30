"""A paid attempt is distinct from preventing a link or completing the day."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength import vault_choices as page
from strength.adventure import conduit_report as report
from strength.adventure import grid_policy, vault_results, vault_west


class Contact(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        requests = {
            report.digest(q): q
            for q in report.volley.cases(report.rejoin.frozen())
            if q["lane"] == "square" and q["retry"] in (7, 42, 48)
        }
        cls.sample = {}
        with lzma.open(report.PUBLIC / report.TAPE) as stream:
            for raw in stream:
                key, v = json.loads(raw)
                if key in requests:
                    q = requests.pop(key)
                    cls.sample[q["retry"], q["finish"]] = v | {"q": q}
                if not requests:
                    break
        assert not requests and len(cls.sample) == 9

    def test_whole_ledger(self):
        self.assertEqual(report.verify(), {"primary": "square", "quarantined": {}})
        cases = page.finish(report.PUBLIC)["finish"]
        self.assertEqual(cases["square/initial/separate"]["link"], 1)
        self.assertEqual(cases["square/additional/combined"]["cost"], 2)
        self.assertEqual(page.render(), page.PAGE.read_bytes())

    def test_conditional_probabilities(self):
        # A warrior at 1 hp has to withstand every dart separately, or just the sum.
        separate = 1 - (F(31, 40) ** 4)
        self.assertEqual(report.chance(1, True), separate)
        self.assertEqual(report.chance(1, False), F(3839, 5120))
        self.assertEqual(report.chance(8, False), report.chance(1, False))
        self.assertLess(report.chance(8, True), separate)
        self.assertEqual(report.chance(21, True), 0)
        with self.assertRaises(ValueError):
            report.chance(0, True)

    def test_decision_precedes_warning(self):
        one = self.sample[7, "combined"]
        many = self.sample[7, "separate"]
        for v in (one, many):
            (f,) = v["volley"]
            self.assertEqual(
                (f["at"], f["rolls"], f["atRange"]), (14430, [3, 5, 4, 2], 5)
            )
            self.assertEqual(v["actors"][0][2][1], 2)
        self.assertTrue(vault_results.early(one))
        self.assertEqual(many["stop"], "var")
        self.assertEqual(many["at"], 14436)
        (c,) = vault_results.witness(many)
        self.assertEqual(
            (c["actor"], c["warrior"], c["var"]), ("warlock", "13/20", "2/5")
        )
        self.assertFalse(any(x[2] == "cast-counterspell" for x in many["spells"]))
        self.assertTrue(all(x[0] < 14436 for x in many["advanceBudget"]))

    def test_an_earlier_hit_can_make_a_teammates_attack_decisive(self):
        self.assertEqual(self.sample[48, "cantrip"]["stop"], "var")
        for arm in ("combined", "separate"):
            v = self.sample[48, arm]
            self.assertTrue(vault_results.early(v))
            self.assertEqual(v["actors"][0][2][4], 1)
            last = next(
                h for h in v["hitsWest"] if h["id"] == "west-3" and h["after"]["dead"]
            )
            self.assertEqual(
                (last["by"], last["amount"], last["before"]["hp"]), ("warlock", 4, 2)
            )
        for arm in report.volley.ARMS:
            v = self.sample[42, arm]
            self.assertTrue(vault_results.early(v))
            self.assertEqual(v["actors"][0][2][1], 3 if arm == "cantrip" else 2)

    def test_reject_misassigned_damage_and_payment(self):
        v = self.sample[7, "separate"]
        for change in (
            {"target": "west-1"},
            {"seen": ["west-1", "west-2"]},
            {"bloody": False},
            {"rank": 1},
            {"rolls": [3, 5, 4, 4]},
        ):
            altered = deepcopy(v)
            altered["volley"][0].update(change)
            with self.assertRaises(ValueError):
                report.paid(altered)
        wrong = deepcopy(v)
        wrong["actors"][0][2][1] += 1
        with self.assertRaisesRegex(ValueError, "reserve"):
            report.paid(wrong)
        wrong = deepcopy(v)
        wrong["volley"][0]["atRange"] = 30
        with self.assertRaises(grid_policy.RangeConflict):
            report.geometry("square", None, wrong)
        wrong = deepcopy(v)
        wrong["hitsWest"][0]["amount"] += 1
        with self.assertRaisesRegex(ValueError, "early damage"):
            report.unchanged(wrong, self.sample[7, "cantrip"])

    def test_both_ready_isnt_two_automatic_interruptions(self):
        watch = next(
            x
            for x in report.windows()
            if x["mode"] == "square" and x["plan"] == "rested"
        )
        self.assertEqual(
            [watch[k] for k in ("runs", "linked", "both", "multiple")], [64, 32, 32, 14]
        )
        rows = report.data(report.PUBLIC / "prior.csv")
        cohort = [x for x in rows if x["mode"] == "square" and x["screen"] == "1"]
        self.assertEqual(len(cohort), 17)
        self.assertEqual(sum(int(x["observedLink"]) for x in cohort), 8)
        warning = deepcopy(self.sample[7, "separate"])
        warning["advanceBudget"].append([14430, "west-2", "2e-guard-attack", "main"])
        with self.assertRaisesRegex(ValueError, "additional turn"):
            vault_west.advance(warning, self.sample[7, "cantrip"])
