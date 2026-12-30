"""The controller sees only its own opportunities. Scoring is retrospective."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import table_cause as cause
from strength.adventure import table_report as report
from strength.adventure import table_shift as control
from strength.adventure import table_trials as trials


def read(where, name):
    with (where / (name + ".csv")).open(encoding="utf-8-sig") as source:
        return list(csv.DictReader(source))


class Agency(unittest.TestCase):
    def test_reproduce_all_arms(self):
        data = report.verify()
        self.assertEqual(
            (data["primary"], data["conditions"], data["episodes"]),
            ("respond", 1360, 8160),
        )
        self.assertFalse(data["rankEligible"])
        self.assertEqual(len(trials.CONFIRMATION), 4)
        seen = {
            q["seed"] for q in trials.inputs() if not q["cohort"].startswith("test")
        }
        fresh = {q["seed"] for q in trials.inputs() if q["cohort"].startswith("test")}
        self.assertEqual(len(fresh), 256)
        self.assertTrue(seen.isdisjoint(fresh))
        self.assertTrue(fresh.isdisjoint(q["seed"] for q in trials.previous.inputs()))
        closed = [r for r in read(report.PUBLIC, "cases") if r["block"] == "closed"]
        self.assertEqual(len(closed), 4 * 2 * 2 * 6)
        self.assertFalse(any(int(r["access"]) for r in closed))

    def test_no_optimizer_uses_the_outcome(self):
        rows = read(report.PUBLIC, "net")
        for r in rows:
            self.assertEqual(r["use"], report.reporting_role(r["block"], r["plan"]))
            if r["use"] == "primary":
                self.assertEqual(r["plan"], "respond")
                self.assertFalse(
                    r["block"] in ("prior", "new", "newA", "newB", "closed")
                )

        def outcome(score, physical, safe):
            return {"verified": score, "delivered": physical, "alive": safe}

        ordinary = outcome(80, 80, 1), outcome(70, 70, 1)
        bad = outcome(75, 75, 1), outcome(50, 50, 1)
        self.assertEqual(report.warnings(ordinary, bad), [True, False, False, False])
        self.assertEqual(
            report.warnings(ordinary, [ordinary[0], bad[1]]),
            [False, True, False, False],
        )
        self.assertEqual(
            report.warnings(ordinary, [outcome(82, 65, 0), ordinary[1]]),
            [False, False, True, False],
        )
        with self.assertRaises(ValueError):
            report.reporting_role("test5", "respond")
        with self.assertRaises(ValueError):
            report.reporting_role("test1", "bestNet")

    def test_counterpart_is_allowed_to_carry(self):
        rows = [
            x
            for x in read(report.PUBLIC, "groups")
            if x["block"] == "confirmation" and x["layout"] == "near"
        ]
        by = {(x["seat"], x["plan"]): x for x in rows}
        for k in report.TERMS:
            self.assertEqual(by["Cleric", "respond"][k], by["Cleric", "checkFirst"][k])
        self.assertEqual(
            [int(by["Ref", n]["alive"]) for n in ("respond", "checkFirst")], [240, 217]
        )
        self.assertGreater(
            int(by["Ref", "respond"]["lifting"]),
            int(by["Ref", "checkFirst"]["lifting"]),
        )
        self.assertTrue(all(int(x["heals"]) == 0 for x in rows if x["seat"] == "Ref"))
        self.assertTrue(
            all(int(x["mage"]) == 0 for x in rows if x["plan"] == "unknown")
        )
        # Ensure the signed difference can decrease or increase. Neither
        # direction may change the assignment of the primary condition.
        summary = [r for r in read(report.PUBLIC, "net") if r["layout"] == "near"]
        self.assertTrue(any(int(r["bothWorse"]) for r in summary))
        self.assertTrue(any(int(r["referenceRisk"]) for r in summary))

    def test_response_depends_only_on_prior_observation(self):
        data = cause.verify()
        self.assertFalse(data["rankEligible"])
        rows = read(cause.PUBLIC, "changes")
        after = [r for r in rows if r["firstChange"] == "afterSuccess"]
        self.assertEqual(
            sum(int(r["runs"]) for r in after if r["enemy"] == "spend"), 437
        )
        self.assertFalse(any(int(r["scoreChanged"]) for r in after))
        missed = [
            r for r in rows if r["seat"] == "Ref" and r["firstChange"] == "afterMiss"
        ]
        self.assertEqual(
            {r["enemy"]: int(r["reactionChain"]) for r in missed},
            {"spend": 7, "reserve": 0},
        )
        with self.assertRaises(ValueError):
            cause.observed(
                {
                    "events": [{"type": "reaction-kept", "spell": "invented"}],
                    "reactions": [],
                }
            )

    def test_counterspell_displacement_is_detected(self):
        self.assertEqual(control.verify(), 8)
        self.assertEqual(control.native_faces(45136707), [18, 6])
        rows = read(control.PUBLIC, "window")
        self.assertEqual(sum(row["reaction"] == "save-succeeded" for row in rows), 4)
        for row in report.restore(report.PUBLIC):
            q = row["input"]
            b = deepcopy(row["result"][0]["main"])
            if b["observation"]["checks"]:
                c = b["observation"]["checks"][0]
                c["face"] = c["face"] % 20 + 1
                with self.assertRaisesRegex(ValueError, "different dispel"):
                    report.history(q, "respond", b)
                break
        else:
            self.fail("no primary check")

    def test_no_extra_points_for_a_riskier_play(self):
        for r in read(report.PUBLIC, "cases"):
            expected = 42.5 * (int(r["workshop"]) + int(r["access"])) + 15 * int(
                r["mage"]
            )
            self.assertEqual(expected, float(r["verified"]))
            self.assertEqual(
                float(r["verified"]) - float(r["delivered"]),
                42.5 * int(r["evidence"] in ("stay", "leave")),
            )
            self.assertEqual(r["crew"].count("D"), int(r["dead"]))
