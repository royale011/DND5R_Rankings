from collections import Counter
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import giant_choices as groups
from strength.adventure import giant_relay as scout
from strength.adventure import giant_reserve as listeners
from strength.adventure.captive_report import data


class Deployment(TestCase):
    def test_decisions(self):
        self.assertEqual(groups.root(-1, 3), "1/4")
        self.assertEqual(groups.root(1, -3), "1/4")
        self.assertEqual(groups.root(0, 0), "tie")
        self.assertEqual(groups.root(1, 2), "")
        self.assertEqual(groups.root(1, 0), "1")
        self.assertRaises(ValueError, groups.summarize, [])
        for key in groups.ROUTES:
            specs = list(groups.specs(key))
            self.assertEqual(len(specs), 16)
            self.assertTrue(
                all(
                    q["info"] == {"map": False, "local": True, "ask": True}
                    for q in specs
                )
            )

    def test_quiet_probe_is_distinct(self):
        scout.build()
        rows = data(scout.PUBLIC / "repeats.csv")
        self.assertEqual(len(rows), 4)
        self.assertTrue(
            all(
                r["wallAttempts"] == "4"
                and r["barrelAttempts"] == "5"
                and int(r["firstWall"]) < 20
                and int(r["firstBarrel"]) < 15
                for r in rows
            )
        )

    def test_guide_and_layout(self):
        groups.posts.build()
        groups.build()
        rows = data(groups.PUBLIC / "sessions.csv")
        scores = data(groups.PUBLIC / "summary.csv")
        groups.verify_starts(rows)
        self.assertRaises(
            ValueError,
            groups.verify_starts,
            [{**rows[0], "start": "f" * 64}, *rows[1:]],
        )
        self.assertRaises(ValueError, groups.verify_starts, rows[1:])
        self.assertEqual(
            Counter(q["plan"] for q in rows), {k: 32 for k in groups.PLANS}
        )
        for q in rows:
            self.assertEqual(q["rankEligible"], "False")
            self.assertEqual(
                int(q["low"]),
                45 * (int(q["first"]) + int(q["second"])) + 10 * int(q["map"]),
            )
            self.assertLessEqual(int(q["low"]), int(q["high"]))
            if q["plan"] != "rotate":
                self.assertEqual(int(q["sent"]), 2 if q["plan"] == "posts" else 0)
        for t in scores:
            case = [
                v
                for v in rows
                if (v["plan"], v["version"], v["window"])
                == (t["plan"], t["version"], t["road"])
                and t["batch"] in ("both", v["batch"])
            ]
            self.assertEqual(len(case), int(t["n"]))
            for k in ("low", "high"):
                self.assertEqual(F(t[k]), F(sum(int(v[k]) for v in case), len(case)))
            self.assertEqual(
                F(t["partialCeiling"]),
                sum(
                    F(45 * (4 - int(x[k])), 16 * len(case))
                    for x in case
                    for k in ("firstThrough", "secondThrough")
                    if 0 < int(x[k]) < 4
                ),
            )

    def test_no_automatic_transfer(self):
        listeners.build()
        for row in data(listeners.PUBLIC / "reserve.csv"):
            self.assertEqual(row["before"], "0")
            if row["after"] == "1":
                self.assertLess(int(row["heard"]), int(row["when"]))
                self.assertIn(row["recipient"], ("wizard", "warlock"))
