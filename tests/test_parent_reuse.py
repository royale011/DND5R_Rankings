from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import parent_review as report
from strength.adventure import patrol_parent as probe
from strength.adventure import skill_parent
from strength.adventure.captive_report import data


class ParentReuse(TestCase):
    def test_ward_unavailable_or_triggered(self):
        monk, hunter, champion = probe.SELECTED
        seen = {"observed": 1}
        self.assertNotEqual(probe.rule(monk, True, {}), probe.EMPTY)
        self.assertEqual(probe.rule(monk, True, seen), probe.EMPTY)
        self.assertEqual(probe.rule(monk, True, dict(seen, fort=1)), "custody")
        self.assertEqual(probe.rule(monk, True, dict(seen, heal=1)), "heal")
        self.assertEqual(probe.rule(hunter, True, dict(seen, defence=1)), "defence")
        self.assertEqual(probe.rule(hunter, True, dict(seen, slay=1)), "slay")
        self.assertEqual(probe.rule(hunter, False, seen), "card")
        self.assertEqual(probe.rule(champion, True, seen), "initiative")
        self.assertEqual(probe.rule("other", True, seen), "unreviewed")

    def test_real_margins(self):
        proof = report.verify()
        self.assertFalse(proof["rankEligible"])
        grouped = data(report.PUBLIC / "guard.csv")
        self.assertEqual(len(grouped), 6)
        self.assertEqual(sum(int(q["n"]) for q in grouped), 3432)
        self.assertEqual(sum(int(q["hit"]) for q in grouped), 601)
        self.assertEqual(sum(int(q["sameOutcome"]) for q in grouped), 2042)
        for row in grouped:
            self.assertEqual(
                int(row["n"]),
                sum(
                    int(row[k])
                    for k in (
                        "hit",
                        "card",
                        "custody",
                        "heal",
                        "initiative",
                        "slay",
                        "defence",
                    )
                ),
            )
        values = data(report.PUBLIC / "skills.csv")
        self.assertEqual(
            sum(int(row["forms"]) == int(row["reused"]) for row in values), 371
        )
        self.assertEqual(sum(row["sameDistribution"] == "True" for row in values), 366)
        self.assertEqual(
            sum(
                row["inherited"] == "1" and row["sameAnswer"] == "False"
                for row in values
            ),
            5,
        )

    def test_reweight_before_sharing(self):
        # A high and low modifier, with opposite menu shares.
        hi = ((15, False),) * 3
        lo = ((-1, False),) * 3
        cohort = {a: ((lo, F(1)),) for a in ((k, "") for k in report.budget.CLASSES)}
        t = skill_parent.Checks(cohort)
        base, _ = t.add("base", ((hi, F(1, 4)), (lo, F(3, 4))))
        new, share = t.apply("base", ((hi, F(3, 4)), (lo, F(1, 4))))
        self.assertEqual(share, 1)
        self.assertNotEqual(base, new)
        self.assertEqual(len(new), 286)
        with self.assertRaises(ValueError):
            t.apply("base", ((hi, F(1, 4)), (lo, F(1, 2))))
        with self.assertRaises(ValueError):
            t.apply("base", ((hi, F(1, 4)), (hi, F(3, 4))))

    def test_misses_are_evaluated(self):
        first = ((0, False),) * 3
        floor = ((0, True),) * 3
        cohort = {(k, ""): ((first, F(1)),) for k in report.budget.CLASSES}
        t = skill_parent.Checks(cohort)
        t.add("base", ((first, F(1)),))
        result, share = t.apply("base", ((first, F(1, 4)), (floor, F(3, 4))))
        self.assertEqual(share, F(1, 4))
        self.assertEqual(len(result), 286)
