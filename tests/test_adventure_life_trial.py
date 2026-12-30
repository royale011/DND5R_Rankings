import csv
import gzip
import json
import unittest
from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import life_preview as page
from strength.adventure import life_report as report
from strength.adventure import life_review as audit
from strength.adventure import life_room as engine
from strength.adventure import life_trial as trial
from strength.adventure import survival_score as life
from strength.adventure.validation import digest


def read(name):
    with (trial.PUBLIC / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class LifeTrial(unittest.TestCase):
    def test_protected_days_and_no_overlapping_addend(self):
        self.assertEqual(trial.UNTOUCHED, {"1E", "3D", "2C", "3C", "4B"})
        self.assertEqual(len(trial.TRIAL), 15)
        for pct in (5, 10, 15):
            for day in trial.UNTOUCHED:
                self.assertEqual(trial.mix(day, (30, 35), (-50, 100), pct), (30, 35))
        self.assertEqual(trial.mix("4D", (0, 0), (25, 25), 5), (F(5, 4),) * 2)
        self.assertEqual(trial.mix("2D", (10, 40), (-50, 30), 10), (4, 39))
        self.assertEqual(life.WEIGHTS, (0, 10, 20))
        for w in (-1, True, 0, 10.0, 20):
            with self.assertRaises(ValueError):
                trial.mix("4D", (10, 10), (25, 25), w)
        with self.assertRaises(ValueError):
            trial.mix("4D", (2, -1), (0, 0), 10)

    def test_split_and_bounds(self):
        sample = life.facts(audit.NAMES, "AHDU", [True, True, False, None], "cleric")
        out = trial.outcome("4D", (10, 10), sample)
        self.assertEqual(out[1], (100, 100))
        self.assertEqual(out[2], (F(100, 3), F(200, 3)))
        self.assertEqual(out[3], (50, 75))
        sample["survival"] = (70, 75)
        with self.assertRaises(ValueError):
            trial.outcome("4D", (10, 10), sample)

    def test_rebuild_and_preview(self):
        meta = report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["counts"]["fresh"]["first"], 3072)
        self.assertEqual(meta["counts"]["initial"]["first"], 4608)
        self.assertEqual(meta["counts"]["initial"]["blade"], 1536)
        self.assertGreater(meta["pairedChecks"]["fresh"]["sword"], 50000)
        self.assertEqual(page.preview(), page.OUTPUT.read_bytes())
        self.assertEqual(len(read("fresh-net.csv")), 45)
        self.assertEqual(len(read("net.csv")), 120)
        self.assertEqual(len(read("timing.csv")), 6)
        for r in read("screen.csv") + read("net.csv") + read("fresh-net.csv"):
            for k in ("Low", "High"):
                self.assertAlmostEqual(
                    float(r["survival" + k]),
                    (float(r["self" + k]) + 3 * float(r["allies" + k])) / 4,
                    delta=0.000002,
                )
            if r.get("id") in trial.UNTOUCHED:
                self.assertEqual(r["taskLow"], r["w15Low"])
            if "study" in r:
                for w in trial.SHARES:
                    want = (100 - w) * float(r["taskLow"]) + w * float(r["survivalLow"])
                    self.assertAlmostEqual(
                        want / 100, float(r[f"w{w:02}Low"]), delta=0.000002
                    )

    def test_denominator_and_timing(self):
        rows = read("fresh-pairs.csv")
        cases = [
            r for r in rows if r["study"] == "rush-breast" and r["class"] == "Fighter"
        ]
        self.assertEqual(len(cases), 512)
        self.assertTrue(all(r["goals"] == r["refGoals"] for r in cases))
        self.assertEqual(
            [int(r["seed"]) for r in cases if float(r["teamDelta"]) != 0],
            [31027780, 31027910],
        )
        timing = {
            (r["opening"], r["aura"]): int(r["rogueDead"]) for r in read("timing.csv")
        }
        self.assertEqual((timing["first", "normal"], timing["first", "self"]), (66, 41))
        self.assertEqual(timing["wait", "normal"], timing["wait", "self"])
        self.assertEqual(timing["wait", "normal"], 19)
        self.assertEqual(timing["wait", "reference"], 10)

    def test_cold_seats_and_costs(self):
        # Rebuild the real selected packets, not mock sheets, and sample
        # action/payment traces across every class plus the reference.
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "cold"
            versions, runner = engine.prepare(root)
            stored = json.loads(
                gzip.decompress((trial.PUBLIC / "observations.json.gz").read_bytes())
            )
            meta, batches = stored["fresh"]["first"]
            self.assertEqual(meta["program"], runner.parent.name)
            cases = {}
            for info, items in zip(meta["batches"], batches, strict=True):
                plan, name, version = info[:3]
                address = versions[plan, name]
                self.assertEqual(address.name, version)
                params = [items[i]["q"] for i in [0, 79]]
                runs = engine.stone_days.jobs(
                    [*engine.stone_days.NODE, str(runner), str(address)], params, 1, 2
                )
                self.assertEqual(runs, [items[i] for i in [0, 79]])
                cases[name] = items
            # Reject unpaid action, duplicate charge, remote aura, a false
            # return and a fictitious movement speed even with a valid seed.
            bad = deepcopy(
                next(
                    r
                    for r in cases["Cleric"]
                    if any(x[1] == "cleric" for x in r["paid"])
                )
            )
            bad["paid"] = [v for v in bad["paid"] if v[1] != "cleric"]
            with self.assertRaises(ValueError):
                audit.measure(bad)
            bad = deepcopy(cases["Wizard"][0])
            bad["withdrawal"]["all"] = not bad["withdrawal"]["all"]
            with self.assertRaises(ValueError):
                audit.measure(bad)
            bad = deepcopy(cases["Paladin"][0])
            next(e for e in bad["effects"] if e["type"] == "aura")["feet"] = 15
            with self.assertRaises(ValueError):
                audit.measure(bad)
            bad = deepcopy(
                next(
                    r
                    for r in stored["fresh"]["rush-breast"][1]
                    if r["q"]["who"] == "Fighter"
                )
            )
            next(e for e in bad["effects"] if e["type"] == "surge-dash")[
                "remaining"
            ] = 2
            with self.assertRaises(ValueError):
                audit.measure(bad)
            blade = next(
                r
                for batch in stored["initial"]["blade"][1]
                for r in batch
                if any(e["type"] == "blade" for e in r["effects"])
            )
            next(e for e in blade["effects"] if e["type"] == "blade")["damage"] += 1
            with self.assertRaises(ValueError):
                audit.measure(blade)
            fewer = stored["fresh"]["walk"][1]
            fewer.pop()
            stored["fresh"]["walk"][0]["rows"] = digest(fewer)
            with self.assertRaises(ValueError):
                report.indexed(stored["fresh"], True)
