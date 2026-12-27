import subprocess
from collections import Counter
from pathlib import Path
from unittest import TestCase

from strength.adventure import giant_versions as g
from strength.adventure.captive_report import data


class Giants(TestCase):
    def test_weapon_selection(self):
        subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                str(Path(__file__).with_name("adventure-giant-versions.test.mjs")),
            ],
            check=True,
        )

    def test_positions(self):
        original = g.reference()
        self.assertEqual(len(original), 16)
        for t in original.values():
            g.order(t, t, "MM")
            self.assertRaises(ValueError, g.order, t, t, "XMM")
            self.assertTrue(0 <= g.assess("record", t)["low"] <= 100)
        self.assertRaises(
            ValueError,
            g.tables,
            [(v, t) for v, t in [("MM", next(iter(original.values())))] * 2],
        )

    def test_all_entrances(self):
        g.build()
        rows = data(g.PUBLIC / "sorties.csv")
        self.assertEqual(
            Counter(r["version"] for r in rows),
            {k: 16 for k in ("record", "reach", "MM", "XMM")},
        )
        for row in rows:
            self.assertEqual(
                int(row["low"]),
                45 * sum(row[k] == "halted" for k in ("first", "second"))
                + 10 * int(row["receipt"]),
            )
            self.assertTrue(int(row["low"]) <= int(row["high"]) <= 100)
            self.assertEqual(row["rankEligible"], "False")
            if row["version"] == "XMM":
                self.assertEqual(row["rocks"], "0")
                self.assertLessEqual(int(row["prone"]), int(row["tree"]))
                self.assertLessEqual(int(row["poison"]), int(row["throws"]))
        summary = data(g.PUBLIC / "summary.csv")
        self.assertEqual(len(summary), 24)
        for q in summary:
            selected = [
                r
                for r in rows
                if q["version"] == r["version"]
                and r["window"] == q["window"]
                and q["batch"] in ("both", r["batch"])
            ]
            self.assertEqual(len(selected), int(q["n"]))
            for key in ("receipt", "both", "dead", "stock"):
                self.assertEqual(sum(int(r[key]) for r in selected), int(q[key]))
