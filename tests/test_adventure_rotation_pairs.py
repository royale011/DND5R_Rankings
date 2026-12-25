import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import gunner_results as guns
from strength.adventure import repeated_scoring as scoring
from strength.adventure import rotation_report as study
from strength.adventure import rotation_scoring as paired
from strength.adventure.captive_report import data


class RotationCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seats = tuple(paired.Start(*v) for v in study.control.pilot.draws())
        cls.plan = paired.Rotation((cls.seats[:286], cls.seats[286:]))

    def test_unique_seats_and_fresh_starts(self):
        with self.assertRaises(ValueError):
            replace(self.plan, pilot=(self.seats[1].seed,))
        with self.assertRaises(ValueError):
            paired.Rotation((self.seats[:286], self.seats[:286]))
        with self.assertRaises(ValueError):
            paired.Rotation((self.seats[:286], self.seats[286:-1] + (self.seats[-2],)))
        with self.assertRaises(ValueError):
            replace(self.seats[0], seed=2**32)
        with self.assertRaises(ValueError):
            replace(self.seats[0], order=(0, 1, 2, 2))

    def test_substitute_repartitions_actions_but_not_people(self):
        no = scoring.Leaf("no", 0, 0)
        one = scoring.Leaf("yes", 1, 1)
        own = [(v, one) for v in self.seats]
        ref = [(v, no) for v in self.seats]
        results = self.plan.compare(study.DESIGN, own, reversed(ref))
        self.assertEqual(paired.summarize(results)["net"], 1)
        self.assertFalse(paired.summarize(results)["rankEligible"])
        with self.assertRaises(ValueError):
            self.plan.compare(study.DESIGN, own, ref[:-1])
        with self.assertRaises(ValueError):
            self.plan.compare(study.DESIGN, own, ref + [ref[-1]])
        with self.assertRaises(ValueError):
            self.plan.compare(
                study.DESIGN,
                own,
                ref[:-1] + [(replace(self.seats[-1], order=self.seats[-2].order), no)],
            )

    def test_one_station_is_still_one_opening(self):
        raw = {"first": 1, "lower": 1, "upper": 10, "arrived": 1}
        variant = raw | {"lower": 10}
        tree = study.fort([variant] + [raw] * 7, "same", "paid")
        self.assertEqual(study.DESIGN.collapse(tree), (F(17, 96), F(10, 12)))
        with self.assertRaises(ValueError):
            study.DESIGN.collapse(tree, formal=True)
        with self.assertRaises(ValueError):
            study.fort([variant] + [raw] * 6, "same", "paid")

    def test_actual_reference_and_each_branch(self):
        self.assertEqual(guns.verify(), 176)
        self.assertEqual(study.verify(), 144)
        rows = data(study.PUBLIC / "pairs.csv")
        self.assertTrue(
            all(
                x["rankEligible"] == "False"
                and F(x["low"]) <= F(x["net"]) <= F(x["high"])
                for x in rows
            )
        )

        def score(arm, which, pace, grid, batch):
            return next(
                F(v["net"])
                for v in rows
                if (v["mission"], v["choice"], v["pace"], v["grid"], v["batch"])
                == (arm, which, pace, grid, batch)
            )

        for v in rows:
            if v["choice"] == "trained":
                where = (v["pace"], v["grid"], v["batch"])
                other = score(v["mission"], "fire", *where)
                self.assertGreater(F(v["net"]), other)
        self.assertLess(
            score("road", "trained", "rush", "square", "all"),
            score("road", "knife", "rush", "square", "all"),
        )
        self.assertGreater(
            score("road", "trained", "rush", "alternating", "all"),
            score("road", "knife", "rush", "alternating", "all"),
        )
        self.assertEqual(score("same", "trained", "rush", "square", "all"), F(154, 572))
