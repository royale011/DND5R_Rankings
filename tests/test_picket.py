"""The public checkpoints must be verifiable without an execution cache."""

import unittest
from collections import Counter

from strength import picket_view as view
from strength.adventure import grid_policy
from strength.adventure import picket_audit as checks
from strength.adventure import picket_matrix as matrix
from strength.adventure import picket_redirect as blades
from strength.adventure import picket_report as report


def read(file):
    return report.read(report.PUBLIC / file)


def numeric(r):
    return {k: int(v) if v.lstrip("-").isdigit() else v for k, v in r.items()}


class Guards(unittest.TestCase):
    def test_corner_and_budget(self):
        entry = {
            "start": [11, 13],
            "end": [11, 14],
            "paid": 10,
            "budget": 10,
            "path": [{"point": [11, 14], "step": 10}],
        }
        self.assertEqual(checks.trail("square", entry), 10)
        with self.assertRaises(grid_policy.RangeConflict):
            checks.trail("square", dict(entry, budget=5))
        with self.assertRaisesRegex(grid_policy.RangeConflict, "not on H1"):
            checks.allowed((12, 11), (13, 10))
        self.assertTrue(checks.allowed((12, 11), (13, 11)))
        self.assertFalse(checks.visible((11, 13), (13, 11), True))
        self.assertFalse(checks.visible((12, 11), (13, 11), False))
        self.assertTrue(checks.visible((11, 11), (15, 10), True))

    def test_second_attack_trigger_before_outcome(self):
        e = {
            "type": "attack",
            "id": "watch-chief",
            "weapon": "Scimitar",
            "j": 0,
            "after": 0,
            "target": "cleric",
        }
        v = {
            "party": [{"id": "cleric", "point": [9, 12]}, {"id": "warlock", "point": [8, 12]}],
            "guards": [{"id": "watch-chief", "point": [10, 12]}],
            "operation": {"log": [e]},
        }
        self.assertIsNone(blades.opportunity({"contact": v}))
        v["party"][1]["point"] = [9, 13]
        self.assertEqual(blades.opportunity({"contact": v}), 0)
        e["j"] = 1
        self.assertIsNone(blades.opportunity({"contact": v}))

    def test_switch_only_after_a_failed_ruler(self):
        rows = {r: {(1, 9): r} for r in grid_policy.MODES}

        def check(mode, k, v):
            grid_policy.consistent(mode != "square", "bad square")

        self.assertEqual(grid_policy.choose(rows, check)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(rows, lambda *_: grid_policy.consistent(False, "bad map"))

    @classmethod
    def setUpClass(cls):
        cls.meta = report.public()
        cls.data = [numeric(r) for r in read("runs.csv.gz")]
        cls.ix = matrix.index(cls.data)
        cls.counts = {(r["style"], r["case"], r["grid"], r["side"]): numeric(r) for r in read("summary.csv")}

    def test_manifest_and_coverage(self):
        self.assertFalse(self.meta["rankEligible"] or self.meta["scoresWritten"])
        self.assertEqual(len(self.data), 27216)
        self.assertEqual(len(self.ix), 288)
        self.assertEqual(self.meta["primary"], "square")
        self.assertTrue(
            all(
                not v["quarantined"]
                for section in (self.meta, self.meta["distance"])
                for v in section["geometry"].values()
            )
        )
        with self.assertRaises(ValueError):
            matrix.index(self.data[:1] * 2)

    def test_diagnostic_not_substituted(self):
        r = [numeric(x) for x in read("distance.csv.gz")]
        self.assertEqual(len(r), 1512)
        for t in r:
            key = t["style"], t["before"], t["case"], t["side"]
            src = "archive" if t["seed"] < report.p.I.BLOCKS["repeat"][0] else "repeat"
            a = self.ix[key][src, t["level"], t["seed"]]
            self.assertEqual((t[t["before"] + "_stop"], t["driver"]), (a["stop"], a["driver"]))
            if t["first"] == "javelin":
                self.assertTrue(t["squareFeet"] <= 30 < t["alternatingFeet"])
            elif t["first"] == "target":
                self.assertNotEqual(t["squareTarget"], t["alternatingTarget"])
        self.assertEqual(
            Counter(t["first"] for t in r if t["style"] == "covered" and t["before"] == "square"),
            {"target": 217, "javelin": 145},
        )

    def test_intent_does_not_precede_flight(self):
        for (arm, g, c, s), group in self.ix.items():
            for other in matrix.COMMON.get(arm, ()):
                peers = self.ix[other, g, c, s]
                self.assertEqual(group.keys(), peers.keys())
                self.assertTrue(
                    all(
                        v["untilRun"] == peers[k]["untilRun"] and v["flight"] == peers[k]["flight"]
                        for k, v in group.items()
                    )
                )

    def test_first_attack_vs_darkness(self):
        def totals(arm):
            stats = [self.counts[arm, k, "square", "all"] for k in ("scout", "wade")]
            return tuple(
                sum(t[m] for t in stats)
                for m in ("n", "out", "shot", "kill", "stillReleased", "wolf", "control")
            )

        self.assertEqual(totals("standFast"), (362, 63, 0, 0, 0, 63, 244))
        self.assertEqual(totals("answer"), (362, 63, 15, 10, 4, 57, 250))
        self.assertEqual(totals("covered"), (362, 63, 51, 36, 6, 33, 274))
        self.assertEqual(totals("coveredSteps"), (362, 63, 51, 38, 6, 31, 276))
        intercept = [
            numeric(t)
            for t in read("intercept.csv.gz")
            if t["before"] == "square" and t["style"] == "covered"
        ]
        self.assertTrue(
            all(e["target"] != e["sourceRunner"] for e in intercept if e["down"] and e["released"])
        )
        self.assertEqual(sum(e["down"] for e in intercept), 37)
        self.assertEqual(sum(e["who"] == "replacement" and e["down"] for e in intercept), 2)

    def test_gear_and_first_round(self):
        for r in self.data:
            if r["style"] in ("covered", "coveredSteps"):
                self.assertEqual((r["revealed"], r["prepSeconds"]), (1, 12))
            if r["style"] == "alarm":
                self.assertEqual((r["revealed"], r["prepSeconds"], r["case"]), (0, 6, "camp"))
        rows = read("first.csv.gz")
        self.assertTrue(all(r["early"] == "1" for r in rows if r["style"] == "answerLight"))
        self.assertTrue(all(r["firstActions"] == "0" for r in rows if r["style"] == "anchor"))

    def test_more_than_one_change_of_target_and_single_caretaker(self):
        revised = [numeric(t) for t in read("second.csv.gz") if t["style"] == "routine"]
        self.assertEqual(sum(t["switches"] for t in revised), 131)
        self.assertEqual(sum(t["prior"] != t["now"] for t in revised), 10)
        covered = [r for r in read("assign.csv.gz") if r["style"] == "routine" and r["now"] == "controlled"]
        self.assertEqual(len(covered), 69)
        self.assertTrue(all(r["prior"] == "unresolved" and int(r["swaps"]) >= 1 for r in covered))

    def test_common_starts_and_gaps(self):
        measures, history = matrix.contrast(self.ix, [])
        self.assertEqual(measures, [numeric(r) for r in read("changes.csv")])
        self.assertEqual(history, [numeric(r) for r in read("history.csv")[-2:]])
        for place in ("scout", "wade"):
            r = next(
                x
                for x in measures
                if x["case"] == place
                and x["grid"] == "square"
                and x["level"] == 0
                and x["base"] == "answer"
                and x["variant"] == "covered"
            )
            self.assertEqual((r["n"], r["controlGapChange"], r["loss"], r["refLoss"]), (76, -2, 0, 0))

    def test_page(self):
        self.assertEqual(view.render(), view.PAGE.read_bytes())
        self.assertNotIn(b"@@PANEL@@", view.render())
