"""Regenerate the decision tables without any local run folder."""

import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from strength import advance_view as view
from strength.adventure import advance_observe as obs
from strength.adventure import advance_report as report
from strength.adventure.chapter_trials import save


def data(key):
    return report.read(report.PUBLIC / key)


def subset(group, **filters):
    return [x for x in group if all(x[k] == str(v) for k, v in filters.items())]


class Results(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = report.public()
        cls.rows = data("arrival.csv.gz")
        cls.armor = data("armor.csv.gz")

    def test_sources(self):
        self.assertFalse(self.proof["rankEligible"] or self.proof["scoresWritten"])
        self.assertEqual(self.proof["primary"], "square")
        self.assertTrue(all(not t["quarantined"] for t in self.proof["geometry"].values()))
        self.assertEqual(len(self.proof["geometry"]), 28)
        self.assertEqual(sum(v[0] for v in self.proof["cells"].values()), 4536 + 344 * 2 + 339 + 100)

    def test_early_light(self):
        sample = subset(self.rows, grid="square", case="scout", plan="ordinary")
        self.assertEqual(len(sample), 181)
        self.assertEqual(sum(r["ready"] == "1" for r in sample), 91)
        for r in self.rows:
            self.assertEqual(int(r["march"]), 6000)
            self.assertEqual(int(r["cost"]), int(r["casts"]) * 12)
            if r["firstEnd"]:
                self.assertLessEqual(int(r["firstEnd"]), int(r["pause"]))
                self.assertEqual(int(r["firstEnd"]) - int(r["atFork"]), 3600)
            if r["plan"] == "initial":
                self.assertEqual(r["ready"], "0")
                self.assertEqual(r["again"], "")
            if r["plan"] == "ordinary":
                self.assertEqual(r["ready"], r["told"])
            if r["plan"] == "guide":
                self.assertEqual(r["ready"], max(r["told"], r["guide"]))
            if int(r["ready"]):
                self.assertEqual(int(r["again"]) + 3600 - int(r["arrive"]), int(r["remaining"]))
                self.assertGreater(int(r["remaining"]), 0)
            if r["plan"] != "delayed":
                self.assertEqual(r["equivalent"], "1")

    def test_paired_movement(self):
        for c, delta in [("scout", -1), ("wade", -2)]:
            (row,) = subset(data("paired.csv"), case=c, grid="square", level=0, plan="ordinary")
            self.assertEqual((row["n"], int(row["netChange"])), ("76", delta))
            self.assertGreater(int(row["fullChange"]), 0)
            self.assertGreater(int(row["refChange"]), int(row["fullChange"]))

    def test_armor_not_a_free_recovery(self):
        for r in self.armor:
            self.assertEqual(int(r["beforeSlots"]) + 1, int(r["afterSlots"]))
            self.assertEqual(r["recovered"], "1")
            self.assertEqual(int(r["beforeCast"]), int(r["beforeSlots"] != "0"))
            match = "post" if int(r["beforeCast"]) else "hold"
            self.assertEqual(r["pre_stop"], r[match + "_stop"])
            self.assertEqual(r["pre_spare"], r[match + "_spare"])
            self.assertEqual(
                int(r["post_shield"]) + int(r["post_missiles"]) + int(r["post_spare"]) + 1,
                int(r["afterSlots"]),
            )
        a = subset(data("slots.csv"), grid="square", slots="one", policy="post")
        self.assertEqual(sum(int(r["held"]) for r in a), 48)
        self.assertEqual(sum(int(r["wizardDead"]) for r in a), 11)

    def test_kennel(self):
        group = data("kennel.csv")
        c = subset(group, plan="parley", grid="square")
        self.assertEqual((len(c), len({r["key"] for r in c})), (23, 8))
        for r in group:
            adv = r["hostile"] == "1"
            bonus = r["guided"] == "1"
            self.assertEqual(bonus, r["plan"] in ("touched", "neutralHelp") and int(r["feet"]) <= 5)
            # Closed form independent of the paired draws and enumeration.
            n = 2 if adv else 1
            for dc, k in [(15, "ways"), (10, "foodIfProvided")]:
                odds = sum(
                    Fraction(21 - dc + int(r["bonus"]) + d, 20) ** n for d in (range(1, 5) if bonus else (0,))
                ) / (4 if bonus else 1)
                self.assertEqual(odds, Fraction(int(r[k]), int(r["total"])))

    def test_chains(self):
        self.assertEqual(obs.free_chance(1), 0)
        self.assertEqual(obs.free_chance(2), Fraction(21, 100))
        self.assertEqual(obs.free_chance(3), Fraction(4305, 10000))
        with self.assertRaises(ValueError):
            obs.free_chance(-1)
        c = subset(data("cover.csv.gz"), grid="square")
        self.assertEqual(len(c), 148)
        self.assertTrue(all(6 <= int(t["spent"]) <= 11 for t in c))
        self.assertEqual(sum(t["shotAt"] != "" for t in c), 23)

    def test_tables(self):
        numbers = {
            "n",
            "level",
            "unlit",
            "told",
            "guide",
            "ready",
            "casts",
            "cost",
            "control",
            "wolf",
            "out",
            "follow",
            "shot",
            "kill",
            "stillReleased",
            "lost",
            "rally",
            "open",
            "standing",
            "dead",
            "zero",
            "slots",
            "paidSpells",
            "heldOpen",
            "idleLight",
            "covered",
            "seed",
        }
        values = [
            {k: (int(v) if k in numbers else None if k == "exposed" and not v else v) for k, v in r.items()}
            for r in self.rows
        ]
        with tempfile.TemporaryDirectory() as d:
            for key, rows in zip(("summary", "paired", "history"), report.tables(values), strict=True):
                save(Path(d), key, rows)
                self.assertEqual(
                    (Path(d) / (key + ".csv")).read_bytes(), (report.PUBLIC / (key + ".csv")).read_bytes()
                )

    def test_html(self):
        self.assertEqual(view.render(), view.PAGE.read_bytes())
        self.assertNotIn(b"@@DATA@@", view.render())
