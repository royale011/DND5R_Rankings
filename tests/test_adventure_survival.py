"""Regression checks for the survival sensitivity run. No released score is read."""

import csv
import json
import unittest
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import survival_census as legacy
from strength.adventure import survival_pair as pair
from strength.adventure import survival_report as report
from strength.adventure import survival_score as score


class Outcomes(unittest.TestCase):
    def test_one_person_once_and_unresolved_bounds(self):
        crew = tuple("abcd")
        result = score.team(
            crew,
            [
                score.Member("a", True, True, True),
                score.Member("b", True, False),
                score.Member("c", None, None),
                score.Member("d", False, False),
            ],
            "a",
        )
        self.assertEqual(result["survival"], (50, 75))
        self.assertEqual(result["self"], (100, 100))
        self.assertEqual(result["allies"], (F(100, 3), F(200, 3)))
        self.assertEqual(result["exit"], (25, 50))
        self.assertEqual(result["together"], (0, 0))
        self.assertEqual(score.compare((50, 75), (25, 100)), (-50, 50))
        self.assertEqual(score.compare((75, 75), (75, 75)), (0, 0))
        with self.assertRaises(ValueError):
            score.team(crew, [score.Member("a", True, True)] * 4, "a")
        with self.assertRaises(ValueError):
            score.Member("a", False, True)
        with self.assertRaises(ValueError):
            score.bounds(4, 1, 4)

    def test_stable_or_present_is_not_an_automatic_rescue(self):
        self.assertEqual(score.end_state(0, False, True), "S")
        self.assertEqual(score.end_state(0, False, True, safe=True), "H")
        self.assertEqual(score.end_state(0, False, False, safe=True), "U")
        self.assertEqual(score.end_state(5, False, False, pending=True), "U")
        self.assertEqual(score.end_state(0, True, False), "D")
        with self.assertRaises(ValueError):
            score.end_state(1, True, False)

    def test_weight_and_overlap(self):
        self.assertEqual(len(score.CARDS), 20)
        for card in score.CARDS:
            t = score.trial(card, (35, 35), (-50, -50))
            self.assertEqual(t["uniform10"], (F(53, 2), F(53, 2)))
            self.assertEqual(t["uniform20"], (18, 18))
            self.assertEqual(
                t["protected20"], (35, 35) if card in ("1E", "3D") else (18, 18)
            )
            self.assertEqual(score.combine(card, (12, 45), (-90, 32), 0), (12, 45))
        self.assertEqual(score.combine("2D", (0, 0), (25, 25), 10), (F(5, 2), F(5, 2)))
        for w in (True, 1, 11, -1):
            with self.assertRaises(ValueError):
                score.combine("2D", (0, 0), (0, 0), w)

    def test_raw_counts_are_balanced(self):
        data = [1, [0, True, False], [[0.7, "ADUS"]] * legacy.N]
        record = legacy.reduce_side(data)
        self.assertEqual(legacy.checked_side(record), (70, (25, 75)))
        with self.assertRaises(ValueError):
            legacy.checked_side((*record[:-1], legacy.N))
        data[-1][0] = [2, "A?DA"]
        with self.assertRaises(ValueError):
            legacy.reduce_side(data)
        with self.assertRaises(ValueError):
            legacy.trials.observe("not the original experiment")


def read(name):
    with (report.PUBLIC / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class RecordedOutcomes(unittest.TestCase):
    def test_reproduce_tables(self):
        quick = report.verify()
        self.assertFalse(quick["rankEligible"])
        self.assertEqual(
            (quick["gateRuns"], quick["custodyReadings"], quick["cases"]),
            (2304, 1045, 6016),
        )
        census = legacy.verify()
        self.assertFalse(census["rankEligible"])
        self.assertEqual(
            (
                census["identities"],
                census["paths"],
                census["identityLevels"],
                census["pairs"],
            ),
            (574, 575, 11260, 7206400),
        )
        self.assertEqual(census["controls"], len(census["editions"]))
        self.assertEqual(sum(census["protected10"].values()), 2256)

    def test_no_double_count_and_actual_payment(self):
        rows = read("cases.csv")
        trials = [
            x
            for x in rows
            if x["pace"] == "ordinary"
            and x["plan"] == "volunteer"
            and x["comparison"] == "reference"
        ]
        self.assertEqual(len(trials), 128)
        self.assertEqual(sum(x["leftOutside"] == "YYYY" for x in trials), 116)
        self.assertEqual(sum(x["leftTaskLo"] == "100" for x in trials), 109)
        self.assertEqual(sum(x["rightOutside"] == "YYYY" for x in trials), 41)
        self.assertTrue(
            all(
                x["protected10Low"] == x["taskLow"]
                and x["protected20High"] == x["taskHigh"]
                for x in trials
            )
        )
        self.assertTrue(all(x["rightHeals"] == "0" for x in trials))
        self.assertTrue(any(x["rightAssist"] != "0" for x in trials))
        z = [
            x
            for x in rows
            if x["pace"] == "ordinary"
            and x["plan"] == "volunteer"
            and x["comparison"] == "withoutHealing"
        ]
        self.assertEqual(sum(x["rightOutside"] == "YYYY" for x in z), 50)
        self.assertEqual(sum(x["extraGroup"] == "sameView" for x in z), 82)
        with (report.PUBLIC / "gate.jsonl").open() as f:
            r = next(
                v
                for v in map(json.loads, f)
                if any(c[3] == "Healing Word" for c in v["care"])
            )
        original = pair.mountain(r, "cleric")
        self.assertEqual(original.healed, original.spent)
        forged = deepcopy(r)
        forged["care"] += r["care"]
        with self.assertRaises(ValueError):
            pair.mountain(forged, "cleric")
        with self.assertRaises(ValueError):
            pair.mountain(r, "withoutHealing")
        with self.assertRaises(ValueError):
            pair.mountain(r, "reference")

    def test_alive_in_captivity_and_external_rescue(self):
        cases = {
            x["condition"]: x
            for x in read("custody.csv")
            if x["seed"] == "2255029"
            and x["plan"] == "observe"
            and x["pace"] == "react"
            and x["source"] == "scenes"
        }
        self.assertEqual(
            [cases[k]["observedAlive"] for k in ("low", "high", "donor", "wake")],
            ["4", "4", "4", "3"],
        )
        self.assertEqual(cases["high"]["held"], "1")
        self.assertEqual(cases["high"]["outside"], "3")
        self.assertEqual(cases["high"]["survivalLow"], "75")
        self.assertEqual(cases["high"]["survivalHigh"], "100")
        self.assertEqual(cases["donor"]["outsideHelp"], "1")
        self.assertEqual(cases["donor"]["taskHalvesLow"], "1")
        self.assertEqual(cases["low"]["taskHalvesLow"], "2")

    def test_avoid_attributing_bard_skill_to_wizard(self):
        x = [
            v
            for v in read("cases.csv")
            if v["seed"] == "12104092" and v["rule"] == "square"
        ]
        cases = {(r["plan"], r["comparison"]): r for r in x}
        aid = cases["aid6", "reference"]
        self.assertEqual((aid["leftRole"], aid["rightRole"]), ("Wizard", "Ref"))
        self.assertEqual((aid["leftState"], aid["rightState"]), ("ADAA", "AAAA"))
        self.assertEqual(aid["survivalLow"], "-25")
        self.assertEqual(cases["aid6", "courier"]["survivalLow"], "25")
        self.assertEqual(cases["fetch6", "reference"]["survivalHigh"], "-50")
        self.assertEqual(cases["fetch6", "reference"]["protected10Low"], "53/2")
        self.assertNotEqual(aid["taskLow"], aid["taskHigh"])

    def test_common_benchmark_denominators(self):
        with (legacy.PUBLIC / "days.csv").open(encoding="utf-8-sig") as f:
            days = list(csv.DictReader(f))
        self.assertEqual(
            Counter(row["day"] for row in days), dict.fromkeys(score.CARDS, 8)
        )
        self.assertTrue(
            all(
                sum(int(r[k]) for k in ("active", "dead", "down", "stable", "invalid"))
                == 4 * int(r["pairs"])
                for r in days
            )
        )
        self.assertEqual(sum(int(r["pairs"]) for r in days), 14412800)
        for r in days:
            if r["day"] == "4A":
                self.assertGreater(int(r["noneActive"]), int(r["allDead"]))
            if r["day"] == "3C":
                self.assertEqual(
                    (float(r["survivalNetLow"]), float(r["survivalNetHigh"])), (0, 0)
                )
