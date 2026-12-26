"""Evidence must be net of actual reduction, never a second award for the same die."""

import unittest
from collections import Counter
from fractions import Fraction as F
from types import SimpleNamespace as Actor

from strength.adventure import defense_review as report
from strength.adventure import initiative_arms as order
from strength.adventure import typed_wards as guard
from strength.adventure.captive_report import data


class Components(unittest.TestCase):
    def test_hit(self):
        # Same necrotic rider on a blade. A 13th-level Monk can have
        # removed a portion of it or all of it before Resistance applies.
        for hp in (1, 7, 9, 20):
            for extra in range(1, 25):
                strike = hp + extra
                rage = hp // 2 + extra
                amount = guard.remainder(
                    hp, extra, rage, rage=True, dodge=False, deflect=False
                )
                self.assertEqual(amount, extra)
                self.assertEqual(
                    rage
                    - amount
                    + guard.resist(Counter(), "mourning", "necrotic", amount, True),
                    hp // 2 + extra // 2,
                )
                dodged = strike // 2
                residual = guard.remainder(
                    hp, extra, dodged, rage=False, dodge=True, deflect=False
                )
                self.assertEqual(dodged - residual, hp // 2)
                self.assertEqual(
                    dodged
                    - residual
                    + guard.resist(Counter(), "myrkul", "necrotic", residual),
                    hp // 2 + residual // 2,
                )
                for after in range(strike):
                    tail = guard.remainder(
                        hp, extra, after, rage=False, dodge=False, deflect=True
                    )
                    self.assertEqual(after - tail, max(0, after - extra))
                    final = (
                        after
                        - tail
                        + guard.resist(Counter(), "inoculation", "necrotic", tail)
                    )
                    self.assertEqual(
                        final, max(0, after - extra) + min(after, extra) // 2
                    )

    def test_unavailable(self):
        c = Counter()
        self.assertEqual(guard.resist(c, "mourning", "necrotic", 13, False), 13)
        self.assertEqual(c["noRage"], 1)
        self.assertEqual(guard.resist(c, "mourning", "necrotic", 0, True), 0)
        self.assertEqual(guard.resist(c, "bane", "necrotic", 5), 5)
        self.assertEqual(c["removed"], 0)
        self.assertEqual(guard.resist(c, "fire", "fire", 9), 4)
        self.assertEqual((c["raw"], c["removed"], c["resisted"]), (9, 5, 1))
        with self.assertRaises(ValueError):
            guard.remainder(12, 8, 8, rage=False, dodge=True, deflect=False)
        with self.assertRaises(ValueError):
            guard.remainder(10, 5, 8, rage=True, dodge=True, deflect=False)

    def test_one_bonus(self):
        h = Actor(init=2, hp=125)
        log = Counter()
        with order.priority(h, 4, False, log):
            self.assertEqual(h.init, 2)
        self.assertFalse(log["active"])
        with self.assertRaises(ArithmeticError), order.priority(h, 4, True, log):
            self.assertEqual(h.init, 6)
            raise ArithmeticError
        self.assertEqual((h.init, log["bonus"]), (2, 4))
        with self.assertRaises(ValueError):
            order.place([2, 3, 2], 2, log)
        with self.assertRaises(ValueError):
            report.costs(
                order, "draw", "quickdraw", {"check": 1, "active": 1, "bonus": 10}
            )

    def test_editions(self):
        sources = report.sources(order) + report.sources(guard)
        self.assertEqual(len(sources), 9)
        self.assertEqual({v[0] for v in sources if v[6] == "PHB"}, {"draw", "infernal"})
        self.assertTrue(all(v[7] <= 13 for v in sources))
        with self.assertRaises(ValueError):
            report.costs(
                guard,
                "oath",
                "bane",
                {"resisted": 1, "necrotic": 1, "raw": 4, "removed": 2},
            )


class Receipts(unittest.TestCase):
    def test_observed(self):
        for k in report.CATEGORIES:
            evidence = report.verify(k)
            folder = report.directory(k)
            rows = data(folder / "outcomes.csv")
            self.assertEqual(len(rows), evidence["outcomes.csv"])
            for row in rows:
                n = 8 if row["task"] == "road" else 1
                self.assertEqual(
                    sum(int(row[q]) for q in ("selfSafe", "friends", "dead", "open")),
                    n * int(row["n"]) * 4,
                )
                self.assertEqual(
                    int(row["higher"])
                    + int(row["lowerThanOff"])
                    + int(row["unchangedAfterUse"]),
                    int(row["firedStart"]),
                )
                self.assertEqual(row["rankEligible"], "False")
                self.assertEqual(
                    F(row["net"]), F(int(row["lowerNet"]), int(row["denominator"]))
                )
                if row["arm"] == "off" or row["arm"] in (
                    "bhaal",
                    "cold",
                    "radiant",
                    "poison",
                ):
                    self.assertEqual(F(row["observedChange"]), 0)
                    self.assertEqual(int(row["firedStart"]), 0)
            if k == "order":
                self.assertEqual(evidence["queue.csv"], 2288)
                for r in data(folder / "queue.csv"):
                    self.assertEqual(
                        int(r["prior"]) - int(r["active"]), int(r["passed"])
                    )
                    self.assertGreaterEqual(int(r["passed"]), 0)

    def test_counterfactual_orders(self):
        from strength.adventure import initiative_impact as evaluation

        self.assertEqual(evaluation.verify(), [24, 482])
        for row in data(evaluation.PUBLIC / "phases.csv"):
            for p in ("off", "early", "late", "both"):
                self.assertLessEqual(int(row[p + "_finish"]), int(row[p + "_acquired"]))
            self.assertEqual(
                int(row["both_finish"]) - int(row["early_finish"]),
                int(row["wins1"]) - int(row["losses1"]),
            )
            self.assertEqual(
                int(row["late_finish"]) - int(row["off_finish"]),
                int(row["wins0"]) - int(row["losses0"]),
            )

    def test_shaft_and_reserve(self):
        from strength.adventure import carrier_review as s

        self.assertEqual(
            s.verify(),
            {
                "results.csv": 360,
                "example.csv": 12,
                "comparisons.csv": 288,
                "history.csv": 1722,
            },
        )
        rows = data(s.PUBLIC / "example.csv")
        reports = {
            (z["tape"], z["priority"]): (z["wall"], int(z["delivery"]), int(z["dead"]))
            for z in rows
            if z["enabled"] == "1"
        }
        self.assertEqual(reports["matched", "original"], ("7/6/10/11", 0, 1))
        self.assertEqual(reports["matched", "carrier"], ("", 1, 2))
        self.assertEqual(reports["round", "original"], reports["matched", "original"])
        self.assertEqual(reports["attempt", "original"], ("16", 1, 0))
        ledger = data(s.PUBLIC / "comparisons.csv")
        opposite = [r for r in ledger if r["known"].startswith("opposite")]
        self.assertEqual(sum(r["measure"] == "finish" for r in opposite), 2)
        self.assertEqual(sum(r["measure"] == "safe" for r in opposite), 18)
        for r in ledger:
            self.assertEqual(
                F(r["netChange"]), F(r["change"]) - F(r["referenceChange"])
            )

    def test_timing_does_not_confer_a_free_rope(self):
        from strength.adventure import carrier_line as s

        h = Actor(
            i=0,
            active=True,
            awake=True,
            carry=True,
            flying=False,
            h=Actor(running=False, climbing=False),
            pos=(0, 5, 85),
        )
        g = Actor(knot=True, holding=0, party=[h], queue=[0, "defenders"], loose=False)
        self.assertTrue(s.offer(g))
        for attr, other in (("knot", False), ("loose", True), ("queue", ["defenders"])):
            old = getattr(g, attr)
            setattr(g, attr, other)
            self.assertFalse(s.offer(g))
            setattr(g, attr, old)
        h.flying = True
        self.assertFalse(s.offer(g))
