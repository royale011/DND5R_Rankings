import unittest
from collections import Counter
from fractions import Fraction as F

from strength import lily_overview as site
from strength.adventure import lily_pairs as pairs
from strength.adventure.captive_report import data


class Division(unittest.TestCase):
    def test_strata_match_both_teams(self):
        pairs.verify()
        totals = {}
        expected = {
            (r["identity"], r["mode"], r["support"], r["batch"]): r
            for r in data(pairs.prior.trace.PUBLIC / "account.csv.gz")
        }
        for row in data(pairs.PUBLIC / "paired.csv.gz"):
            k = row["identity"], row["mode"], row["style"], row["wave"]
            n = int(row["n"])
            c = totals.setdefault(k, Counter())
            self.assertEqual(sum(int(row[z]) for z in ("higher", "lower", "same")), n)
            self.assertEqual(
                int(row["entered"]), n * int(row["entry"] in ("both", "hero"))
            )
            self.assertEqual(
                int(row["enteredRef"]), n * int(row["entry"] in ("both", "reserve"))
            )
            c.update(
                {
                    v: int(row[v])
                    for v in (
                        "n",
                        "entered",
                        "enteredRef",
                        "lost",
                        "equal",
                        "lostRef",
                        "equalRef",
                    )
                }
            )
        self.assertEqual(len(totals), 60)
        for (name, grid, rule, w), c in totals.items():
            self.assertEqual(c["n"], 4576)
            for k in ("entered", "lost", "equal"):
                self.assertEqual(int(expected[name, grid, rule, w][k]), c[k])
                self.assertEqual(int(expected["Ref", grid, rule, w][k]), c[k + "Ref"])

    def test_two_social_changes(self):
        table = data(pairs.PUBLIC / "feature.csv")
        self.assertEqual(len(table), 48)
        earlier = {
            (t["identity"], t["mode"], t["style"], t["batch"]): t
            for t in data(pairs.roles.PUBLIC / "dispatch.csv.gz")
        }
        for row in table:
            key = row["mode"], row["style"], row["batch"]
            if row["wis"] == row["persuasion"]:
                name = "Ranger" if row["wis"] == "False" else "Ranger/Fey Wanderer/XPHB"
                for field in (
                    "entered",
                    "disclosed",
                    "first",
                    "second",
                    "third",
                    "fourth",
                    "lost",
                    "equal",
                ):
                    self.assertEqual(row[field], earlier[name, *key][field])
            for part in ("lost", "equal"):
                self.assertEqual(
                    F(row[part + "Net"]),
                    F(
                        int(row[part]) - int(earlier["Ref", *key][part]),
                        48 * int(row["n"]),
                    ),
                )

    def test_ui_contains_only_its_own_comparisons(self):
        page = site.render()
        self.assertEqual(site.PAGE.read_bytes(), page)
        self.assertNotIn(b"@@PAYLOAD@@", page)
        actors = site.collect()
        self.assertEqual(actors["actors"][actors["ref"]][0], "Ref")
        self.assertEqual(len([a for a in actors["actors"] if a[2] == "subclass"]), 524)
        for rec in actors["actors"]:
            self.assertIn(len(rec[-1]), (8, 16))
            for group in rec[-1]:
                self.assertEqual(group[0], 4576)
                self.assertTrue(all(type(j) is int for j in group))
