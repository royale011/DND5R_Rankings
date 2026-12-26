import unittest
from fractions import Fraction as F

from strength.adventure import lily_swap as swap


class Date(unittest.TestCase):
    def test_members(self):
        swap.run()
        rows = swap.data(swap.PUBLIC / "delta.csv")
        self.assertEqual(len(swap.selected()), 36)
        self.assertEqual(len({(t["identity"], t["variant"]) for t in rows}), 35)
        for t in rows:
            self.assertEqual(F(t["earlyNet"]) - F(t["lateNet"]), F(t["shift"]))
            self.assertEqual(
                F(t["earlyNet"]), F(int(t["own"]) - int(t["early"]), 48 * int(t["n"]))
            )
            if t["wave"] == "0":
                self.assertGreater(F(t["earlyNet"]) * F(t["lateNet"]), 0)

    def test_druid_commitment(self):
        w = swap.data(swap.PUBLIC / "witness.csv")
        keyed = {(x["decision"], x["companions"], x["wave"]): x for x in w}
        for outcome in (
            "lost",
            "equal",
            "n",
            "open",
            "safe",
            "clearedFour",
            "releasedFour",
        ):
            for tag in (
                "other",
                "Artificer",
                "Cleric",
                "Cleric+Druid",
                "Cleric+Artificer",
                "Cleric+Druid+Artificer",
            ):
                for b in ("1", "2"):
                    self.assertEqual(
                        keyed["early", tag, b][outcome], keyed["late", tag, b][outcome]
                    )
        with_druid = sum(
            int(e["n"])
            for e in w
            if e["decision"] == "late" and e["companions"] == "Druid"
        )
        self.assertEqual(with_druid, 1440)
