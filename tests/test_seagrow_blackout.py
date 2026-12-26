"""The two enemy choices have the same opening, never an assumed mixture."""

import csv
import unittest
from copy import deepcopy
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

from strength.adventure import seagrow_blackout as sim
from strength.adventure import seagrow_blackout_report as report
from strength.adventure import seagrow_fire_dice as dice
from strength.adventure.departure.routine_runner import load
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/seagrow-aftercare-20261218"


def read(name):
    with (DATA / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Blackout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = load(DATA / "events.json.gz")
        cls.records = sim.inputs()
        cls.results = cls.raw["results"]

    def test_whole_audit(self):
        with TemporaryDirectory() as d:
            root = Path(d) / "report"
            r = report.review(root, self.raw)
            self.assertFalse(r["rankEligible"])
            self.assertEqual(r["cases"], 3200)
            self.assertEqual(
                r["executions"], dict(baseline=3200, wait=1420, fuel=1420, waitFresh=1221, fuelFresh=298)
            )
            for p in root.iterdir():
                self.assertEqual(p.read_bytes(), (DATA / p.name).read_bytes(), p.name)
            self.assertEqual(r["repeatedSeeds"], 32)
            self.assertLess(r["maxRounds"], 192)
        self.assertFalse(any(z["cutoff"] for r in self.results for k, z in r.items() if k != "index"))

    def test_every_margin_from_four_original_people(self):
        by = {}
        for row, case in zip(self.results, self.records, strict=True):
            versions = report.expand(row, case)
            for arm, x in versions.items():
                by.setdefault((case["panel"], arm, case["key"]), []).append(x)
        for r in read("margins.csv"):
            if r["sample"] != "both":
                continue
            party, sub = [by[r["panel"], r["arm"], key] for key in (r["role"], "reference")]
            self.assertEqual(len(party), 2 * len(sub))
            for col, fn in [
                ("life", lambda x: 1 - x["states"].count("D") / 4),
                ("seat", lambda x: x["states"][0] != "D"),
                ("peers", lambda x: 1 - x["states"][1:].count("D") / 3),
                ("gift", lambda x: x["received"] is not None),
                ("allHome", lambda x: x["home"] == 4),
            ]:
                a, b = [100 * fmean(fn(x) for x in values) for values in [party, sub]]
                self.assertAlmostEqual(a - b, float(r[col + "Gain"]))
                self.assertAlmostEqual(a, float(r[col + "Party"]))
                self.assertAlmostEqual(b, float(r[col + "Ref"]))
            self.assertAlmostEqual(float(r["giftGain"]) * 0.325, float(r["supplyDayPP"]))

    def test_no_hindsight_or_automatic_kill(self):
        self.assertTrue(any(x.get("fuel", {}).get("stableHits", 0) > 0 for x in self.results))
        self.assertTrue(
            any(x.get("fuel", {}).get("pursuits", 0) > 0 and x["fuel"]["home"] > 0 for x in self.results)
        )
        self.assertTrue(any(x.get("wait", {}).get("postWords", 0) > 0 for x in self.results))
        for x in self.results:
            if "wait" not in x:
                continue
            self.assertIsNone(x["wait"]["firstChase"])
            self.assertEqual(x["wait"]["prefix"], x["fuel"]["prefix"])
            if x["fuel"]["firstBite"] is not None:
                self.assertGreaterEqual(x["fuel"]["firstBite"], x["baseline"]["first"])
            for key in ("wait", "fuel"):
                if x[key]["received"] is not None:
                    self.assertEqual(x[key]["received"], 64800)
                    self.assertGreater(x[key]["delivered"], 64800)
        late = self.results[9]["wait"]
        self.assertGreater(late["fieldTime"], 64800)
        self.assertIsNone(late["received"])
        self.assertEqual(late["home"], 1)
        self.assertGreater(len(late["pauses"]), 1)
        for i in (2841, 3161):
            case = self.results[i]
            self.assertIsNone(case["baseline"]["opened"])
            self.assertIsNotNone(case["wait"]["opened"])
            self.assertFalse(case["baseline"]["fall"][0][3])
            self.assertGreater(case["fuel"]["firstBite"], case["fuel"]["opened"])

    def test_missing_and_borrowed_results_rejected(self):
        x = next(row for row in self.results if "waitFresh" in row and row["fuel"]["hits"])
        i = x["index"]
        for mutation in ("prefix", "start", "clock", "free", "relabel"):
            y = deepcopy(x)
            if mutation == "prefix":
                y["fuel"]["prefix"] = "other"
            if mutation == "start":
                y["fuel"]["firstChase"] = 0
            if mutation == "clock":
                y["wait"]["arrivals"][0][3] -= 1
            if mutation == "free":
                del y["waitFresh"]
            if mutation == "relabel":
                y["wait"]["swings"] = 1
            with self.assertRaises(ValueError):
                report.expand(y, self.records[i])
        old = next(row for row in self.results if "wait" not in row)
        with self.assertRaises(ValueError):
            report.expand(dict(old, fuel=x["fuel"]), self.records[old["index"]])

    def test_separate_enemy_rolls(self):
        value = load(DATA / "fire-dice.json.gz")
        self.assertFalse(value["rankEligible"])
        self.assertEqual(value["inputs"], sha((DATA / "events.json.gz").read_bytes()))
        self.assertEqual(value["script"], sha(Path(dice.__file__).read_bytes()))
        self.assertEqual(value["driver"], sha(dice.driver()))
        self.assertEqual(value["summary"], sha((DATA / "fire-dice.csv").read_bytes()))
        self.assertEqual(len(value["results"]), 1082)
        rebuilt = dice.check(self.raw, value["results"])
        self.assertEqual(read("fire-dice.csv"), [{k: str(v) for k, v in r.items()} for r in rebuilt])
        with self.assertRaises(ValueError):
            dice.check(self.raw, value["results"][:-1])
