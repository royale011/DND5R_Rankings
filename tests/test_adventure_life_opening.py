"""Shared availability is not a decision or a frequentist casting rate."""

import unittest
from fractions import Fraction as F
from itertools import product

from tools.adventure_life.intervention_compare import BASE, LIFE, PAGES, contrast, read
from tools.adventure_life.intervention_opening import Branch, opening, reference


class InterventionOpening(unittest.TestCase):
    def test_independent_and_campaign(self):
        self.assertEqual(
            opening(level=20, independent=True).branches[0].options(20),
            ("ordinary", "grand"),
        )
        self.assertEqual(
            opening(level=19, independent=True).branches[0].options(19), ("ordinary",)
        )
        spent = {"uses": "ordinary", "rests": 0, "usedAt": 19, "key": "prior"}
        for independent in (True, False):
            q = opening(level=20, independent=independent, history=spent)
            self.assertEqual(q.dues, (1,))
            self.assertEqual(q.advance(1).dues, (0,))
            self.assertEqual(
                opening(level=20, independent=independent, first_twenty=True).dues,
                (0, 1),
            )
        self.assertEqual(opening(level=20, elapsed=1, first_twenty=True).dues, (0,))
        self.assertEqual(opening(level=20, independent=True, known=3).dues, (3,))
        self.assertEqual(opening(level=20, known=3, elapsed=4).dues, (0,))

    def test_no_reset_or_early_roll(self):
        b = opening(level=19, independent=True).branches[0]
        with self.assertRaises(ValueError):
            b.spend(19, "grand", [2, 1])
        pending = b.spend(19, "ordinary")
        self.assertFalse(pending.options(20))
        self.assertIsNot(pending, b)
        active = pending.rest(completed_long_rests=1)
        after = active.spend(20, "grand", (1, 3))
        for n in range(4):
            q = after.rest(completed_long_rests=n)
            self.assertEqual(q.left, 4 - n)
            self.assertEqual(q.options(20), ())
            for use, faces in [("ordinary", None), ("grand", (1, 1))]:
                with self.assertRaises(ValueError):
                    q.spend(20, use, faces)
        self.assertEqual(
            after.rest(completed_long_rests=4).options(20), ("ordinary", "grand")
        )
        self.assertEqual(active.options(20), ("ordinary", "grand"))

    def test_exact_last_use_not_a_repeat_draw(self):
        prior = dict(uses="grand", usedAt=20, key="earned", rests=0)
        partial = dict(**prior, proof="only-faces-missing", noLaterUse=True)
        initial = opening(level=20, history=partial, independent=True)
        self.assertEqual(
            [q.faces for q in initial.branches], list(product(range(1, 5), repeat=2))
        )
        for rests, t in enumerate((0, 0, 1, 3, 6, 10, 13, 15, 16)):
            now = initial.advance(rests)
            self.assertEqual(now.readiness(), F(t, 16))
            self.assertEqual(
                now, opening(level=20, history={**partial, "rests": rests})
            )
            for row in now.branches:
                known = opening(
                    level=20, history={**prior, "rests": rests, "faces": row.faces}
                )
                self.assertEqual(known.dues, (max(0, sum(row.faces) - rests),))
                self.assertEqual(row.options(20), known.branches[0].options(20))
        self.assertEqual(initial.advance(3).advance(2), initial.advance(5))
        self.assertEqual(initial.advance(2).readiness(), F(1, 16))
        self.assertEqual(initial.advance(5).readiness(), F(5, 8))
        self.assertEqual(initial.advance(4).branches[-1].left, 4)

    def test_incomplete_history_is_not_a_prediction(self):
        unknown = opening(level=20)
        self.assertIsNone(unknown.readiness())
        with self.assertRaises(ValueError):
            unknown.advance(1).sensitivity(91, 90, later_rests=0)
        self.assertEqual(opening(level=20, elapsed=1).dues, tuple(range(8)))
        self.assertEqual(unknown.dues, tuple(range(9)))
        self.assertEqual(
            unknown.sensitivity(91, F("94.32"), later_rests=0), F("92.328")
        )
        with self.assertRaises(ValueError):
            unknown.sensitivity(91, 94, later_rests=1)
        for k in [
            opening(level=20, independent=True),
            opening(level=20, known=0),
            opening(level=20, first_twenty=True),
            unknown.advance(8),
        ]:
            with self.assertRaises(ValueError):
                k.sensitivity(90, 90, later_rests=0)
        self.assertEqual(reference()["legacyReady"], "3/5")
        self.assertEqual(reference()["conditionalResidual"], [16, 15, 13, 10, 6, 3, 1])

    def test_elapsed_is_a_rest_not_a_new_observation(self):
        initial = opening(level=20)
        for n in range(9):
            direct = opening(level=20, elapsed=n)
            split = initial.advance(n)
            with self.subTest(rests=n):
                self.assertEqual(direct, split)
                self.assertEqual(direct, initial.advance(n // 2).advance(n - n // 2))
                for value in (direct, split):
                    self.assertEqual(value.dues, tuple(range(9 - n)))
                    self.assertEqual(value.readiness(), F(1) if n == 8 else None)
                    self.assertEqual(
                        sum(bool(z.options(20)) for z in value.branches), 1
                    )
                    if n:
                        with self.assertRaises(ValueError):
                            value.sensitivity(1, 0, later_rests=0)
                    else:
                        self.assertEqual(
                            value.sensitivity(1, 0, later_rests=0), F(3, 5)
                        )

    def test_no_uncertified_use(self):
        wish = dict(uses="grand", usedAt=20, key="w1", rests=1)
        for bad in (
            dict(history=wish),
            dict(history={**wish, "faces": [1, True]}),
            dict(history={**wish, "faces": [0, 1]}),
            dict(history={**wish, "faces": [2, 2]}, first_twenty=True),
            dict(history={**wish, "noLaterUse": False, "proof": "only-faces-missing"}),
            dict(history={**wish, "uses": "ordinary", "faces": [1, 3]}),
            dict(history={**wish, "rests": False}),
            dict(known=2, first_twenty=True),
            dict(known=True),
            dict(elapsed=-1),
            dict(known=4, history=wish),
        ):
            with self.assertRaises(ValueError):
                opening(level=20, **bad)
        with self.assertRaises(ValueError):
            Branch(2, F(1), [1, 2])

    def test_rebuild_all_66_comparisons(self):
        out = contrast()
        self.assertFalse(out["rankEligible"])
        self.assertEqual(out, read(PAGES, "opening-history"))
        record = {tuple(q[:-1]): q[-1] for q in out["rows"]}
        self.assertEqual(len(record), 66)

        def value(scope, topic, partner, role):
            return F(record[scope, topic, partner, role, "all"]["sensitivity"][0])

        self.assertEqual(value("4D", "unclear-patron", 0, LIFE), F("504.8"))
        self.assertEqual(value("4D", "unclear-patron", 1, LIFE), 476)
        self.assertEqual(value("throne", "square", None, BASE), F("504.606"))
        self.assertEqual(value("4E", "square", None, LIFE), F("92.328"))
        self.assertEqual(value("4E", "square", None, BASE), F("87.912"))
        self.assertEqual(
            F(record["4E", "square", None, LIFE, "all"]["sensitivity"][1]), F("16.164")
        )
        old = read(PAGES, "decision")
        self.assertEqual(F(old["series"]["pairs"][2][1]["differentEnd"]), 4)
