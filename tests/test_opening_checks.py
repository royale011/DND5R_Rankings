import unittest
from fractions import Fraction as F

from strength.adventure import opening_checks as q
from strength.adventure import opening_index as sheets
from strength.adventure import sanctum_gates as g


class Opening(unittest.TestCase):
    def test_one_may_not_be_a_list(self):
        self.assertEqual(sheets.stored("Web"), ["Web"])
        self.assertEqual(sheets.stored(""), [])
        self.assertEqual(sheets.stored(["Web"]), ["Web"])
        self.assertRaises(ValueError, sheets.stored, 4)
        self.assertRaises(ValueError, q.distribution, [(1, [{}, {}])], str)
        self.assertRaises(ValueError, q.distribution, [(0.5, [{}])], str)
        self.assertEqual(
            q.distribution([(0.2, [1]), (0.55, [1]), (0.25, [2])], str),
            {"1": F(3, 4), "2": F(1, 4)},
        )

    def test_pact(self):
        row = {
            "slots": [2, 0, 0, 0],
            "known": ["Lesser Restoration"],
            "pact": {"rank": 2, "count": 2},
        }
        self.assertEqual(q.treatment(row), "pact")
        self.assertIsNone(q.treatment(dict(row, pact={"rank": 1, "count": 2})))
        self.assertIsNone(q.treatment(dict(row, pact={"rank": 2, "count": 0})))
        self.assertIsNone(q.treatment(dict(row, known=[])))

    def test_exit(self):
        self.assertFalse(g.phrase(read_seconds=599, journal=True, received=True))
        self.assertTrue(g.phrase(read_seconds=600, journal=True, received=True))
        self.assertTrue(g.phrase(answer=True, victim_area="C2", received=True))
        self.assertRaises(
            ValueError, g.phrase, answer=True, victim_area="C13", received=True
        )
        self.assertTrue(g.gallery(knows=True, heard=True, spoke=605, crossed=664))
        self.assertFalse(g.gallery(knows=True, heard=True, spoke=605, crossed=665))
        self.assertFalse(g.gallery(knows=True, heard=False, spoke=605, crossed=606))
        self.assertIsNone(g.Transit(18, (), True).outcome())
        self.assertTrue(g.Transit(18, ((30, "C13", "tunnels"),)).outcome())
        self.assertIsNone(g.Transit(19, ((30, "C13", "tunnels"),)).outcome())
        self.assertRaises(
            ValueError,
            g.Transit(18, ((30, "C13", "tunnels"), (29, "other", "C4"))).outcome,
        )

    def test_three_barriers(self):
        for name in ("Dispel Magic", "Disintegrate", "Antimagic Field", "Knock"):
            self.assertEqual(
                g.adjudicate("C10", name, paid=True, covered=True),
                "passphrase-still-required",
            )
        self.assertEqual(
            g.adjudicate("Z13", "Knock", paid=True, second=599), "noisy-suppression"
        )
        self.assertEqual(g.adjudicate("Z13", "Knock", paid=True, second=600), "expired")
        self.assertEqual(
            g.adjudicate("Z13", "Dispel Magic", paid=True), "ends-arcane-lock"
        )
        self.assertEqual(
            g.adjudicate("ward", "Dispel Magic", paid=True), "cannot-dispel"
        )
        for k in (False, True):
            self.assertEqual(
                g.adjudicate("ward", "Antimagic Field", paid=True, covered=k),
                "suppressed-in-area" if k else "unprotected",
            )
        self.assertEqual(
            g.adjudicate(
                "ward", "Antimagic Field", paid=True, covered=True, second=3600
            ),
            "unprotected",
        )
        self.assertEqual(
            g.adjudicate("Z13", "Arcane Eye", paid=True), "spent-no-effect"
        )
        self.assertEqual(g.adjudicate("Z13", "Arcane Eye"), "no-proof")

    def test_navigation(self):
        un = (2, False, False)
        high = (8, True, False)
        self.assertEqual(q.travel(8, False, False)[1], F(7, 10))
        self.assertEqual(q.travel(5, True, False)[1], 1)
        self.assertEqual(q.walk((un, un, un, high), True), F(7, 10))
        self.assertEqual(q.walk((un, un, high, high), True), F(91, 100))
        self.assertEqual(q.walk((un, un, high, high), False), F(7, 10))

    def test_tallies(self):
        self.assertEqual(q.verify()["cards"], {"cards": 64309, "carried": 1404})
        summary = q.data(q.PUBLIC / "levels.csv")
        self.assertEqual(sum(int(v["routes"]) for v in summary), 11140)
        self.assertEqual(sum(int(v["observations"]) for v in summary), 29479)
        for lv, n, c in [(4, 569, 80), (19, 547, 1)]:
            rows = q.data(q.PUBLIC / f"level{lv}.csv.gz")
            self.assertEqual(len(rows), n)
            self.assertEqual(sum(v["opposite"] == "True" for v in rows), c)
            self.assertTrue(all(v["rankEligible"] == "False" for v in rows))
            if lv == 4:
                self.assertTrue(
                    any(
                        v["restore_pact"] == "1.0" and v["role"] == "build"
                        for v in rows
                    )
                )
        self.assertEqual(len(q.data(q.PUBLIC / "history.csv")), 2031)


if __name__ == "__main__":
    unittest.main()
