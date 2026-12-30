import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import shrine_exit as shrine


class Resin(unittest.TestCase):
    def test_separate(self):
        q = shrine.After(12, 60, 72, 84)
        for at, x in (
            (11, (None, None)),
            (12, (True, None)),
            (82, (True, None)),
            (84, (True, True)),
        ):
            self.assertEqual(q.verdict(at), x)
        self.assertEqual(shrine.After(12, None, None, None).verdict(8000), (True, None))
        for v in (
            shrine.After(12, None, 40, 45),
            shrine.After(12, 32, 24, 60),
            shrine.After(12, 23, 30, 24),
        ):
            self.assertRaises(ValueError, v.verdict, 60)
        self.assertEqual(shrine.time_to_door(30, 35, protected=False), 18)
        self.assertEqual(shrine.time_to_door(30, 35, protected=True), 12)

    def test_physical_check(self):
        for mod, helped, guided in product(range(-2, 8), (True, False), (True, False)):
            dice = list(
                product(
                    range(1, 21),
                    range(1, 21) if helped else (1,),
                    range(1, 5) if guided else (0,),
                )
            )
            p = F(sum(max(x, y) + d + mod >= 20 for x, y, d in dice), len(dice))
            self.assertEqual(shrine.success(mod, helped, guided), p)
        self.assertEqual(shrine.success(-1, True, False), 0)

    def test_time(self):
        poor = ((-1, 0, 0), (-1, 0, 0))
        self.assertIsNone(shrine.progress(poor, "crew")[1])
        self.assertEqual(shrine.progress(poor, "both"), shrine.progress(poor, "self"))
        self.assertEqual(shrine.progress(poor, "self")[1], 20)
        self.assertEqual(shrine.progress(poor, "self")[0][1], 1 - F(19, 20) ** 10)
        alone = ((-1, 0, 1),)
        p = shrine.success(-1, False, True)
        qs, mean = shrine.progress(alone, "guidance")
        self.assertEqual(qs[0], 0)
        self.assertEqual(qs[1], 1 - (1 - p) ** 9)
        self.assertEqual(qs[2], 1 - (1 - p) ** 45)
        self.assertEqual(mean, 1 / (1 - (1 - p) ** 9) + 1 / p)
        good = ((7, 1, 0), (5, 1, 0), (-1, 0, 1))
        self.assertEqual(
            shrine.progress(good, "both")[0][0],
            1 - (1 - shrine.success(7, True, True)) * F(19, 20),
        )
        self.assertEqual(shrine.progress(((7, 1, 0), (5, 1, 1)), "guidance")[0][0], 0)

    def test_previous(self):
        shrine.run()
        rows = shrine.data(shrine.PUBLIC / "trials.csv.gz")
        panel = [v for v in rows if v["wave"] == "0" and v["role"] != "replacement"]
        for method, no in (
            ("crew", 72907),
            ("guidance", 47814),
            ("self", 0),
            ("both", 0),
        ):
            group = [t for t in panel if t["method"] == method]
            self.assertEqual(sum(int(q["observed"]) for q in group), 1358046)
            self.assertEqual(sum(int(q["noPath"]) for q in group), no)
            self.assertTrue(
                all(
                    float(q["by6"]) <= float(q["by60"]) <= float(q["by300"])
                    for q in group
                )
            )
        for row in shrine.data(shrine.PUBLIC / "bounds.csv.gz"):
            self.assertEqual(row["bothFull"], row["assumed"])
            self.assertEqual(row["selfFull"], row["assumed"])
