import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import foundry_trail as path
from strength.adventure.captive_report import data
from strength.score_ranges import Span


class Visit(unittest.TestCase):
    def test_agreement(self):
        q = path.Contact(0)
        with self.assertRaises(ValueError):
            replace(q, accepted=12)
        with self.assertRaises(ValueError):
            replace(q, factory=100, via="caught", evidence="directions")
        with self.assertRaises(ValueError):
            replace(q, factory=100, via="independent")
        noOffer = replace(q, factory=100, via="independent", evidence="verified route")
        one = path.Contact(0, 5, 9, 10, 11, 12, 20, "owl", "tracked it")
        other = replace(one, accepted=None)
        self.assertEqual(path.merge(10, one, one), "single")
        self.assertEqual(path.merge(12, one, other), "only-first")
        self.assertEqual(path.merge(12, noOffer, one), "only-second")
        self.assertEqual(path.merge(13, one, one), "together")
        event = path.landing.Commission(0, 11, delivered=24, external=26)
        self.assertEqual(one.receipt(25, event).low, F(1, 2))
        self.assertEqual(one.receipt(26, event).low, F(3, 4))
        self.assertRaises(ValueError, other.receipt, 26, event)
        self.assertRaises(ValueError, one.receipt, 26, replace(event, delivered=14))

    def test_late_offer_never_governs_earlier_outcomes(self):
        lead = path.Contact(0, factory=15, via="independent", evidence="witness")
        later = replace(lead, address=49, met=60, asked=61, accepted=62)
        self.assertEqual(later.known(10), path.Contact(0))
        self.assertEqual(later.known(45), lead)
        unasked = path.landing.Commission(
            0, None, separated=16, destroyed=30, outside_observed=True, delivered=60
        )
        informed = replace(unasked, accepted_rosa=62)
        for stamp, expected in (
            (9, Span(0, 1)),
            (30, Span(F(1, 2), 1)),
            (59, Span(F(1, 2), 1)),
            (60, Span.point(1)),
            (62, Span.point(1)),
        ):
            self.assertEqual(lead.receipt(stamp, unasked), expected)
            self.assertEqual(later.receipt(stamp, informed), expected)
        self.assertEqual(later.receipt(60, unasked), Span.point(1))
        self.assertRaises(ValueError, later.receipt, 62, unasked)
        self.assertRaises(ValueError, path.Contact(0).receipt, 30, unasked)
        self.assertRaises(ValueError, lead.receipt, 30, replace(unasked, separated=12))
        self.assertEqual(
            path.compare(65, lead, unasked, later, informed), Span.point(0)
        )
        self.assertEqual(
            path.compare(
                65, lead, unasked, path.Contact(0), path.landing.Commission(0, None)
            ),
            Span(0, 1),
        )
        self.assertRaises(
            ValueError,
            path.compare,
            65,
            lead,
            unasked,
            path.Contact(1),
            path.landing.Commission(1, None),
        )

    def test_shared_check(self):
        role = (0, 2, False, 1, False, False)
        self.assertEqual(path.miss(role), F(11, 20))
        self.assertEqual(path.exceptions(role, role), F(11, 20))
        self.assertEqual(path.exceptions(role, (1, *role[1:])), F(11, 20) ** 2)
        expert = (0, 4, True, 1, False, False)
        self.assertEqual(path.miss(expert), F(9, 20) ** 2)
        self.assertEqual(path.miss((0, 4, False, 10, False, False)), 0)
        self.assertEqual(path.miss((0, 3, False, 1, True, False)), F(3, 8))

    def test_contact_methods(self):
        base = ((2, 2, 2), (False, False, False), False, False, False, False)
        other = (*base[:-1], True)
        team = (base, base, base, base)
        magic = (other, base, base, base)
        paid = path.meet(magic, path.SCENES["located"])
        self.assertEqual(paid, (0, F(11, 20) ** 3))
        self.assertEqual(path.meet(magic, path.SCENES["expended"]), (F(11, 20) ** 3, 0))
        self.assertEqual(path.meet(team, path.SCENES["local"]), (0, 0))
        no = ((0, 0, 0), *base[1:])
        self.assertEqual(path.meet((no,) * 4, path.SCENES["owl"]), (1, 0))

    def test_totals(self):
        path.build()
        output = data(path.PUBLIC / "seen.csv.gz")
        by = {(q["identity"], q["variant"], q["case"]): q for q in output}
        self.assertEqual(len(by), 6840)
        for k, q in by.items():
            self.assertEqual(q["rankEligible"], "False")
            self.assertEqual(
                sum(F(q[t]) for t in ("both", "onlyHere", "onlyOther", "neither")), 1
            )
            self.assertEqual(F(q["net"]), F(q["onlyHere"]) - F(q["onlyOther"]))
            self.assertLessEqual(F(q["unavoidable"]), F(q["sharedDie"]))
            self.assertLessEqual(F(q["windPaid"]) + F(q["spellPaid"]), F(q["found"]))
            if k[2] == "support":
                self.assertLessEqual(
                    F(q["found"]), F(by[k[0], k[1], "located"]["found"])
                )
                self.assertEqual(q["spellPaid"], "0")
        self.assertEqual(by[path.FINDER, "default", "expended"]["found"], "1")
