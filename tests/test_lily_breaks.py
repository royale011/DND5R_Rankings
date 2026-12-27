import unittest
from fractions import Fraction as F

from strength.adventure import lily_breaks as checks
from strength.adventure.captive_report import data


class BeforeRolling(unittest.TestCase):
    def test_no_double_usage(self):
        checks.verify()
        rows = data(checks.earlier.PUBLIC / "readings.csv.gz")
        table = {
            (r["identity"], r["mode"], r["entry"], int(r["wave"]), r["use"]): r
            for r in rows
        }
        self.assertEqual(len(table), 420)
        for (n, m, e, w, k), r in table.items():
            self.assertEqual(r["rankEligible"], "False")
            self.assertEqual(int(r["firstUse"]) + int(r["again"]), int(r["replaced"]))
            if k == "none":
                self.assertEqual(r["replaced"], "0")
            if k in ("once", "wholeOnce", "guardOne") or n.startswith("Wizard/"):
                self.assertEqual(r["again"], "0")
            for p in ("lost", "equal"):
                diff = F(
                    int(r[p]) - int(table[n, m, e, w, "none"][p]), 48 * int(r["n"])
                )
                self.assertEqual(F(r[p + "Added"]), diff)
            if w == 0:
                for key in (
                    "n",
                    "knows",
                    "entered",
                    "freed",
                    "dead",
                    "replaced",
                    "claw",
                    "spent",
                    "equal",
                    "lost",
                ):
                    self.assertEqual(
                        int(r[key]), sum(int(table[n, m, e, b, k][key]) for b in (1, 2))
                    )

    def test_held_windows(self):
        rows = data(checks.PUBLIC / "openings.csv")
        by = {(t["mode"], t["entry"], t["batch"], t["profile"]): t for t in rows}
        self.assertEqual(len(by), 156)
        for (mode, step, b, k), t in by.items():
            count = int(t["n"])
            self.assertEqual(int(t["added"]), int(t["waits"]) * 3600)
            self.assertEqual(t["rankEligible"], "False")
            if k == "late":
                self.assertEqual(t["change"], "")
                self.assertEqual(t["late"], by[mode, step, b, "highOnly"]["delays"])
                self.assertEqual(t["completeWindow"], "False")
            else:
                prior = by[mode, step, b, "guard"]
                self.assertEqual(
                    F(t["change"]), F(int(t["equal"]) - int(prior["equal"]), 48 * count)
                )
                self.assertEqual(t["late"], "0")
