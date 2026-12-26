import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import career_continuity as c
from strength.adventure import celestial_growth as g
from strength.adventure.captive_report import data


class Growth(unittest.TestCase):
    def test_paid_predecessor(self):
        from strength.adventure import career_link as link

        a, b = link.celestial(), link.celestial("Fly")
        self.assertEqual(link.connect(a[:6], linked=True, prior=a[4]), a[5])
        self.assertEqual(a[5].prepared, b[5].prepared)
        self.assertNotEqual(a[5].seal, b[5].seal)
        self.assertRaises(ValueError, link.connect, a[:6], linked=True, prior=b[4])
        self.assertRaises(ValueError, link.connect, a, linked=False, prior=a[1])
        self.assertRaises(ValueError, link.connect, a, linked=True)
        self.assertRaises(
            ValueError, link.connect, a, linked=False, named=True, declared=b[-1].seal
        )
        self.assertEqual(
            link.connect(a, linked=False, named=True, declared=a[-1].seal), a[-1]
        )
        self.assertEqual(link.connect(b, linked=False), b[-1])
        self.assertRaises(
            ValueError,
            link.record,
            "Warlock",
            g.KEY,
            (frozenset({"a|X", "b|X"}), frozenset({"c|X", "d|X", "e|X"})),
            authority=lambda *args: "a" * 64,
        )

    def test_subclass_and_limits(self):
        self.assertFalse(g.grants(1))
        self.assertFalse(g.grants(2))
        self.assertEqual(
            set(g.grants(3)),
            {
                "Aid",
                "Cure Wounds",
                "Guiding Bolt",
                "Lesser Restoration",
                "Light",
                "Sacred Flame",
            },
        )
        self.assertEqual(
            g.audit(5, "Warlock", ["a", "b", "c", "d"], dict.fromkeys("abcd", 3)),
            ("growth", 3, 4, 2),
        )
        self.assertEqual(
            g.audit(3, "Warlock", ["a", "b", "c"], dict.fromkeys("abc", 2)),
            ("growth", 2, 3, 2),
        )
        self.assertIsNone(g.audit(5, "Warlock", ["a", "b"], dict.fromkeys("ab", 3)))
        self.assertRaises(ValueError, g.ordinary, 20)

    def test_every_legal_chain(self):
        for focus, start in product(g.CHOICES, g.FILL):
            last = ()
            for lv in range(1, 20):
                picks = g.ordinary(lv, focus, start)
                self.assertEqual(len(picks), g.source()["Warlock"][lv])
                self.assertEqual(len(picks), len(set(picks)))
                self.assertLessEqual(len(set(last) - set(picks)), 1)
                self.assertTrue(
                    all(0 < g.rank(n) <= min(5, (lv + 1) // 2) for n in picks)
                )
                last = picks
            self.assertEqual(set(last), set(g.MENU))
            self.assertEqual(set(g.ordinary(5, focus, start)) & set(g.CHOICES), {focus})

    def test_specific_book(self):
        raw = {"Acid Rain": 5}
        self.assertEqual(
            g.school_rank(
                "Sorcerer/Skinshifter/HelianasGuidetoMonsterHunting",
                "Sorcerer",
                "Acid Rain",
                raw,
                5,
            ),
            3,
        )
        self.assertRaises(
            ValueError,
            g.school_rank,
            "Bard/Test/HelianasGuidetoMonsterHunting",
            "Bard",
            "Acid Rain",
            raw,
            9,
        )
        self.assertEqual(
            g.school_rank(
                "Bard/Test/HelianasGuidetoMonsterHunting", "Bard", "Acid Rain", raw, 10
            ),
            3,
        )
        self.assertRaises(
            ValueError,
            g.school_rank,
            "Warlock/Test/GuideDrakkenheim",
            "Warlock",
            "Acid Rain",
            raw,
            9,
        )

    def test_flow(self):
        def state(s, other=""):
            return frozenset(s), frozenset(other)

        a = {state("ab"): 1, state("cd"): 1}
        b = {state("ef"): 1, state("cd"): 1}
        self.assertEqual(c.match(a, b), F(1, 2))
        self.assertEqual(c.match(a, {state("ef", "a"): 1, state("cd"): 1}), 0)
        self.assertEqual(c.match(a, {state("ac"): 1, state("ab"): 1}), 0)
        self.assertRaises(ValueError, c.match, {}, a)

    def test_receipts(self):
        c.verify()
        edges = data(c.PUBLIC / "edges.csv")
        self.assertEqual(sum(bool(F(t["unmatched"])) for t in edges), 18)
        rows = data(c.PUBLIC / "measurements.csv")
        self.assertEqual(len(rows), 258)
        self.assertEqual(
            sum(t["case"] == "priority" and float(t["delta"]) != 0 for t in rows), 19
        )
        self.assertTrue(all(float(t["delta"]) == 0 for t in rows if t["level"] == "6"))
        self.assertFalse(any(t["rankEligible"] != "False" for t in rows))
        self.assertEqual(len(data(c.PUBLIC / "namesakes.csv")), 36)


if __name__ == "__main__":
    unittest.main()
