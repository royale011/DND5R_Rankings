import unittest

from strength.adventure import shared_actions_report as study
from strength.adventure.captive_report import data


class Reread(unittest.TestCase):
    def test_two_complete_rotations(self):
        self.assertEqual(study.verify(), 240)
        rows = data(study.PUBLIC / "comparison.csv")
        self.assertEqual(len(rows), 93)
        self.assertEqual(sum(int(x["sameCard"]) for x in rows), 74)
        self.assertEqual(sum(int(x["delivered"]) > 0 for x in rows), 4)
        self.assertTrue(all(v["rankEligible"] == "False" for v in rows))

    def test_original_scope_is_reversible(self):
        base = study.bridge
        before = base.forms.choose
        self.assertNotIn(study.movement.NAME, base.forms.SUBS)
        with base.apply(study.movement.NAME, 0, {}):
            self.assertIs(base.forms.choose, base.identify)
            self.assertIsNot(base.fights.Clash, base.old)
        self.assertIs(base.forms.choose, before)
        self.assertIs(base.fights.Clash, base.old)
        self.assertIs(base.rescue.talk.Mind, base.encounter)

    def test_visible_danger_and_remaining_budget(self):
        decision = study.movement.decision
        info = {
            "reachable": True,
            "healthy": True,
            "danger": False,
            "needs_help": False,
        }
        self.assertEqual(decision("adjacent", **info), "noAlly")
        self.assertEqual(decision("front", **info), "advances")
        self.assertEqual(decision("front", **(info | {"danger": True})), "risk")
        self.assertEqual(decision("front", **(info | {"reachable": False})), "late")
        self.assertEqual(decision("front", **(info | {"healthy": False})), "low")

    def test_no_credit_for_missed_recovery(self):
        payments = data(study.PUBLIC / "payments.csv")
        t = next(
            v
            for v in payments
            if "Long Death" in v["identity"] and v["option"] == "standard"
        )
        self.assertEqual((t["absorbed"], t["one"], t["massive"]), ("7206", "6392", "0"))
        seen = data(study.PUBLIC / "exposure.csv")
        self.assertTrue(all(x["deflect"] == "0" for x in seen if x["permitted"] == "0"))
        for g in ("square", "alternating"):
            for observe in ("front", "approach", "standard"):
                a, b = [t for t in seen if t["grid"] == g and t["option"] == observe]
                self.assertLess(int(a["deflect"]), int(b["deflect"]))
