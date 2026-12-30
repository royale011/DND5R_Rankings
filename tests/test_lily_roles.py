import unittest
from fractions import Fraction as F
from itertools import product

from strength.adventure import lily_help_check as support
from strength.adventure import lily_lock_chance as doors
from strength.adventure import lily_roles as roles
from strength.adventure.captive_report import data


class RoleChecks(unittest.TestCase):
    def test_avoid_reusing_identity(self):
        self.assertEqual(roles.counters({"identity": 24}), {"disclosed": 24})
        self.assertRaises(ValueError, roles.counters, {"identity": 24, "disclosed": 1})

    def test_full_match(self):
        roles.verify()
        entries = data(roles.PUBLIC / "dispatch.csv.gz")
        originals = data(roles.prev.PUBLIC / "episodes.csv.gz")
        old = {
            (r["identity"], r["variant"], r["mode"], r["wave"]): r
            for r in originals
            if r["choice"] == "observed"
        }
        by = {}
        for r in entries:
            self.assertEqual(r["rankEligible"], "False")
            key = r["identity"], r["variant"], r["mode"], r["batch"]
            self.assertNotIn((*key, r["style"]), by)
            by[*key, r["style"]] = r
            if r["style"] == "old":
                prior = old[key]
                for field in (
                    "entered",
                    "dead",
                    "escape",
                    "first",
                    "second",
                    "third",
                    "fourth",
                    "lost",
                    "equal",
                ):
                    self.assertEqual(r[field], prior[field])
            if r["batch"] != "0":
                roles.check(
                    {
                        k: int(r[roles.column(k)])
                        for k in (*roles.ADMISSION, *roles.RESULT)
                    },
                    r["style"],
                )
        for k, r in by.items():
            if k[-1] != "team":
                continue
            later = by[*k[:-1], "team3"]
            self.assertEqual(r["entered"], later["firstTry"])
            self.assertGreaterEqual(int(later["entered"]), int(r["entered"]))
            for p in ("lost", "equal"):
                ref = by["Ref", "", k[2], k[3], "team"]
                self.assertEqual(
                    F(r[p + "Net"]), F(int(r[p]) - int(ref[p]), 48 * int(r["n"]))
                )

    def test_weight_reconstruction(self):
        receipts = data(roles.PUBLIC / "weight.csv.gz")
        for t in receipts:
            f, g, r, s = [
                int(t[k]) for k in ("falthrax", "gorba", "glitter", "sylvarie")
            ]
            self.assertEqual(F(t["equal"]), F(f + g + r + s, 4 * 9152))
            self.assertEqual(F(t["lost"]), F(9 * f + g + r + s, 12 * 9152))
            self.assertEqual(F(t["equalBeforeExit"]), F(4 * (f + g + r) + s, 16 * 9152))
            self.assertEqual(t["changed"] == "True", F(t["equal"]) * F(t["lost"]) < 0)
            if t["breakEven"]:
                q = F(t["breakEven"])
                self.assertEqual(q * f + (1 - q) * F(g + r + s, 3), 0)

    def test_charge_once(self):
        support.verify()
        rows = data(support.PUBLIC / "account.csv.gz")
        for r in rows:
            if r["batch"] == "0":
                continue
            z = {
                k: int(r[roles.column(k)])
                for k in (*roles.ADMISSION, *roles.RESULT, *support.EXTRA)
            }
            support.check(z, r["support"], r["identity"] == "Rogue/Soulknife/XPHB")
            self.assertEqual(z["prep"], 6 * (z["spell"] + z["song"]))
            if r["identity"] != "Rogue/Soulknife/XPHB":
                self.assertEqual(z["psiHit"], 0)
            self.assertRaises(
                ValueError,
                support.check,
                {**z, "carried": z["song"] + 1},
                r["support"],
                False,
            )

    def test_rolls(self):
        doors.verify()
        for bonus, adv, guide, die in product(
            (-1, 0, 5, 7, 10), (True, False), (True, False), (0, 8, 10)
        ):
            outcomes = [
                max(i, j if adv else i) + bonus + g + b >= 15
                for i, j, g, b in product(
                    range(1, 21),
                    range(1, 21),
                    range(1, 5) if guide else (0,),
                    range(1, die + 1) if die else (0,),
                )
            ]
            self.assertEqual(
                F(sum(outcomes), len(outcomes)), doors.one(bonus, adv, guide, die)
            )
        paid = doors.lines("Tools", 4, 1, 1, 8, 1, 1)
        free = doors.lines("Tools", 4, 1, 1, 8, 0, 1)
        self.assertEqual(paid[0], free[0])
        self.assertLess(sum(paid), sum(free))
        self.assertEqual(sum(doors.lines("noAttempt", 0, 0, 0, 0, 0, 0)), 0)
        self.assertRaises(ValueError, doors.lines, "Tools", 4, 1, 0, 10, 1, 1)
