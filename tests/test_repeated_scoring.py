"""Contracts for production day scoring and independent precision checks."""

import unittest
from fractions import Fraction as F
from unittest.mock import Mock

from strength.adventure import branch_precision as pc
from strength.adventure import repeated_scoring as s
from strength.contracts import Term
from strength.scoring import Replayed, Scores

D4 = s.Site("investigate", "exact", (F(1, 4),) * 4)
DEN = s.Site.repeat("den", 2)
DESIGN = s.Design((D4, DEN))
CELL = ("wizard", 1, "standard", "mixed")


def result(key, n):
    return s.Leaf(key, n, n, True)


def tree(name, children):
    return s.Node(name, tuple(s.Edge(i, "same", a) for i, a in enumerate(children)))


class Sampling(unittest.TestCase):
    def test_exact_faces_around_a_conditional_branch(self):
        children = tree("den", [result("b", 0), result("c", 1)])
        obs = tree(
            "investigate", [result("a", 0), children, result("d", 1), result("e", 0)]
        )
        self.assertEqual(DESIGN.collapse(obs), (F(3, 8),) * 2)
        other = tree(
            "den",
            [
                result("skip", 0),
                tree("investigate", [result(str(i), 1) for i in range(4)]),
            ],
        )
        self.assertEqual(DESIGN.collapse(other), (F(1, 2),) * 2)

    def test_more_choices_do_not_buy_more_weight(self):
        first = tree("den", [result("a", 0), result("b", 1)])
        second = result("without conditional", 1)
        batch = s.cohort(
            DESIGN,
            [1, 2],
            [s.Pair(2, second, result("r2", 0)), s.Pair(1, first, result("r1", 0))],
        )
        self.assertEqual([x.seed for x in batch], [1, 2])
        self.assertEqual(s.paired_bounds(batch)["low"], F(3, 4))
        self.assertNotEqual(s.paired_bounds(batch)["low"], F(2, 3))

    def test_missing_count_and_changed_prefix_fail_closed(self):
        a, b = result("a", 0), result("b", 1)
        for v in [
            tree("different", [a, b]),
            tree("den", [a]),
            tree("den", [a, a]),
            tree("den", [a, tree("den", [b, a])]),
            s.Node("den", (s.Edge(0, "one", a), s.Edge(1, "two", b))),
            s.Node("den", (s.Edge(1, "same", a), s.Edge(1, "same", b))),
        ]:
            with self.assertRaises(ValueError):
                DESIGN.collapse(v)
        for probs in [(0, 1), (F(1, 8), F(1, 2)), (0.5, 0.5)]:
            with self.assertRaises(ValueError):
                s.Site("bad", "exact", probs)
        with self.assertRaises(ValueError):
            s.Site("bad", "sample", (F(1, 3), F(2, 3)))
        with self.assertRaises(ValueError):
            s.Leaf("ignored", True, 1)

    def test_release_is_atomic_and_reuses_domain_weights(self):
        bank = Mock(spec=Scores)
        bank.level_terms.return_value = (
            Term("day.0", "days", 0, 0.07),
            Term("day.1", "days", 0, 0.13),
            Term("field.0", "field", 0, 0.1),
        )
        changes = Replayed()

        def entry(day):
            plan = s.Enrollment((*CELL, day), "approved", DESIGN, ((20,), (30,)), (10,))
            branches = tree("den", [result("now", 0), result("later", 1)])
            return plan, [
                s.Pair(20, branches, result("r", 0)),
                s.Pair(30, result("yes", 1), result("rr", 1)),
            ]

        rows = {name: entry(name) for name in ("day.0", "day.1")}

        def apply(r):
            return Scores.repeated_days(bank, changes, *CELL, r)

        with self.assertRaises(ValueError):
            apply({"day.0": rows["day.0"]})
        wrong = {**rows, "day.1": rows["day.0"]}
        with self.assertRaises(ValueError):
            apply(wrong)
        for bad in (s.Leaf("test", 1, 1), s.Leaf("pending", 0, 1, True)):
            r = entry("day.1")
            r[1][0] = s.Pair(20, bad, result("before", 0))
            with self.assertRaises(ValueError):
                apply({**rows, "day.1": r})
        self.assertFalse(changes.terms)
        self.assertEqual(
            apply(rows),
            (Term("day.0", "days", 25, 0.07), Term("day.1", "days", 25, 0.13)),
        )
        bank.level_terms.assert_called_with(*CELL)
        with self.assertRaises(ValueError):
            apply(rows)

    def test_no_reusing_pilot_or_replacing_a_missing_start(self):
        with self.assertRaises(ValueError):
            s.Enrollment((*CELL, "day.0"), "test", DESIGN, ((1,), (2,)), (1,))
        with self.assertRaises(ValueError):
            s.Enrollment((*CELL, "day.0"), "test", DESIGN, ((1,), (1,)))
        one = s.Pair(1, result("own", 1), result("ref", 1))
        for pairs in ([one, one], [one], []):
            with self.assertRaises(ValueError):
                s.cohort(DESIGN, (1, 2), pairs)

    def test_known_and_unsettled_are_not_interchangeable(self):
        paired = [s.Opening(i, (F(3, 4), F(1)), (F(3, 4), F(1))) for i in range(128)]
        r = pc.check(paired)
        self.assertEqual(
            (r["confirmed"], r["low"], r["high"], r["n"]), (0, -25, 25, 128)
        )
        self.assertLess(r["csLow"], -25)
        self.assertGreater(r["csHigh"], 25)
        self.assertEqual(pc.next_step(r, 2, limit=128), "repair")
        self.assertEqual(pc.next_step(r, 80, limit=128), "pending")

    def test_precision_does_not_require_strict_superiority(self):
        current = [s.Opening(i, (F(1), F(1)), (F(1), F(1))) for i in range(1024)]
        a = pc.check(current[:32])
        z = pc.check(current)
        self.assertGreater(a["csHigh"], 0)
        self.assertLess(z["csHigh"], a["csHigh"])
        self.assertAlmostEqual(z["csLow"], -z["csHigh"])
        self.assertEqual(pc.next_step(a, 1, limit=32), "budget")
        self.assertEqual(pc.next_step(a, 1, limit=1024), "sample")
        self.assertEqual(pc.next_step(z, 2, limit=1024), "precision")
        self.assertEqual(pc.lower([0] * 8, 0.025), 0)
        self.assertLess(pc.lower([1] * 8, 0.025), 1)
        self.assertGreater(pc.lower([1] * 100, 0.025), pc.lower([1] * 8, 0.025))

    def test_variance_is_split_at_the_outer_unit(self):
        b, w = pc.components([[F(0), F(0)], [F(1), F(1)]])
        self.assertEqual((b, w), (F(1, 2), 0))
        b, w = pc.components([[F(0), F(1)], [F(1), F(0)]])
        self.assertEqual((b, w), (-F(1, 4), F(1, 2)))
        with self.assertRaises(ValueError):
            pc.components([[1], [1, 2]])
