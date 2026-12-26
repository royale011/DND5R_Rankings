import itertools
import unittest
from fractions import Fraction as F

from strength.adventure import patient_delivery as case


class Delivery(unittest.TestCase):
    def test_one_dose_one_person(self):
        kw = {"opened": 5, "obtained": (1, 2, 3), "other": (2,), "arrived": 70}
        received = case.Treatment("Irven", 1, 76, True)
        self.assertEqual(case.score("frozen", case.clinical(**kw)).low, 0)
        partial = case.clinical(**kw, drinks=[received], deaths=[("Honor", 60 * 86400)])
        self.assertEqual(
            case.score("frozen", partial), case.registry.Span(F(1, 4), F(3, 4))
        )
        self.assertEqual(case.collective(partial), (0, 0))
        for n, t, seen in [
            (1, 80, True),
            (2, 80, True),
            (3, 68, True),
            (3, 80, False),
            (True, 78, True),
        ]:
            with self.assertRaises(ValueError):
                case.clinical(
                    **kw, drinks=[received, case.Treatment("Fenton", n, t, seen)]
                )
        self.assertRaises(
            ValueError, case.clinical, **kw, deaths=[("Fenton", 59 * 86400)]
        )
        self.assertRaises(ValueError, case.clinical, **kw, drinks=[received, received])
        self.assertRaises(ValueError, case.clinical, obtained=(1, 2))
        self.assertRaises(ValueError, case.clinical, opened=0, obtained=(1, 21))
        self.assertRaises(
            ValueError,
            case.clinical,
            **kw,
            drinks=[case.Treatment("Hulil", 3, 78, True)],
        )

    def test_scatter(self):
        event = case.Extraction
        found = event("Wallin", 6, "located", True, False)
        blocked = event("Elise", 12, "protected", True, True)
        clear = event("Karthim", 24, "escaped", True, True)
        after = event("Karthim", 34, "death", False, False, True)
        result = case.rescue(
            [found, blocked, clear, after], level=7, reported=True, defeated=False
        )
        self.assertEqual(result, {"Wallin": None, "Elise": None, "Karthim": True})
        self.assertEqual(case.score("miners", result).low, F(1, 3))
        self.assertRaises(
            ValueError,
            case.rescue,
            [event("Verno", 12, "escaped", True, True)],
            level=7,
        )
        self.assertRaises(ValueError, case.rescue, [found], level=8)
        self.assertRaises(ValueError, case.rescue, [clear, found], level=7)
        self.assertRaises(ValueError, case.rescue, [clear, clear], level=7)
        self.assertRaises(
            ValueError,
            case.rescue,
            [clear, event("Karthim", 30, "death", False, False)],
            level=7,
        )
        self.assertEqual(
            case.rescue([], level=7, reported=True, defeated=True),
            dict.fromkeys(case.MINERS),
        )

    def test_calendar(self):
        self.assertEqual(case.outcomes(59), (1, 1))
        self.assertEqual(case.outcomes(60, before=True), (1, 1))
        self.assertEqual(case.outcomes(60), (F(57, 64), F(57, 64) ** 4))
        self.assertEqual(case.outcomes(54, raw=True)[0], F(31, 32))
        self.assertRaises(ValueError, case.outcomes, 60, 8)
        for n in range(10):
            self.assertEqual(
                case.risk(n, 0),
                F(sum(sum(v) >= 5 for v in itertools.product((0, 1), repeat=n)), 2**n),
            )

    def test_baseline(self):
        case.build()
        t = case.registry.data(case.PUBLIC / "travel.csv")
        self.assertEqual(len(t), 60)
        self.assertTrue(
            all(float(v["upperGap"]) < 0.00011 for v in t if v["additionalDays"] == "0")
        )
        self.assertEqual(len(case.scenarios()), 108)


if __name__ == "__main__":
    unittest.main()
