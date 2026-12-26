import unittest
from fractions import Fraction as F

from strength.adventure import portrait_rules as p
from strength.adventure.captive_report import data


class Restoration(unittest.TestCase):
    def test_local_review(self):
        record = p.selection()
        self.assertEqual(
            (record["level"], record["others"], record["decision"]),
            (5, ["2A", "2B"], "retain"),
        )
        a = ("A", "Gorba", True, True, True, True, False, False)
        b = ("B", "Glitter", True, True, True, True, True, False)
        self.assertEqual(p.uses([a]), {"Gorba"})
        self.assertRaises(ValueError, p.uses, [a, b])
        self.assertEqual(p.uses([a, b], summoned_control=True), {"Gorba", "Glitter"})
        self.assertRaises(ValueError, p.uses, [a, ("A", *b[1:])], summoned_control=True)
        self.assertRaises(ValueError, p.uses, [("C", "Sylvarie", False, *a[3:])])
        self.assertRaises(ValueError, p.uses, [(*a[:-1], True)])

    def test_method(self):
        self.assertEqual(p.attempt(cursed=True, athletics=22), "blocked")
        self.assertEqual(p.attempt(cursed=False, athletics=18), "destroyed")
        self.assertEqual(p.attempt(cursed=False, athletics=17), "psychic-4d6")
        self.assertEqual(
            p.attempt(cursed=False, athletics=22, disruption_needed=True), "unresolved"
        )
        self.assertEqual(
            p.attempt(
                cursed=False, athletics=18, disruption_needed=True, disrupted=True
            ),
            "destroyed",
        )
        self.assertRaises(
            ValueError, p.attempt, cursed=False, splash=True, athletics=20
        )
        self.assertEqual(p.risk(4), 1)
        self.assertEqual(p.risk(25), 0)
        self.assertEqual(p.risk(24), F(1, 1296))

    def test_components(self):
        parameters = {
            "celestial": True,
            "actually_available": True,
            "fresh": True,
            "allowed": True,
            "used": True,
        }
        self.assertTrue(p.application(**parameters))
        for name in parameters:
            self.assertFalse(p.application(**(parameters | {name: False})))
        self.assertEqual(p.attempt(cursed=False, splash=True), "destroyed")
        self.assertEqual(p.attempt(cursed=True, splash=True), "blocked")

    def test_check_or_damage(self):
        a = (7, True, 0, False, False, False)
        b = (-1, False, 7, True, False, False)
        c = (-1, False, 0, False, False, True)
        person = p.trial((a, b, c, c))
        self.assertEqual(person[0], F(1, 2))
        self.assertEqual(person[1], F(1, 2))
        self.assertEqual(person[2], F(1, 2))
        self.assertEqual(person[-1], F(3, 4))
        self.assertEqual(p.trial((a, a, c, c))[1:3], (F(3, 4), 0))

    def test_report(self):
        p.run()
        t = data(p.PUBLIC / "agents.csv.gz")
        self.assertEqual(len(t), 570)
        self.assertEqual(
            sum(v["identity"] == "Wizard" and v["familiar"] == "1.0" for v in t), 1
        )
        self.assertEqual(len(data(p.PUBLIC / "changes.csv.gz")), 2276)
        self.assertTrue(all(v["rankEligible"] == "False" for v in t))


if __name__ == "__main__":
    unittest.main()
