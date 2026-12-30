import unittest
from collections import Counter
from fractions import Fraction as F

from strength.adventure import lily_census as census
from strength.adventure import lily_window as alert
from strength.adventure.captive_report import data


class FieldAudit(unittest.TestCase):
    def test_reviews(self):
        volume = census.audit()
        self.assertEqual(len(volume["inputs"]), 5)
        self.assertEqual(len(volume["program"]), 4)
        self.assertFalse(volume["rankEligible"])
        self.assertRaises(ValueError, census.trial.approach.change, b"altered", "named")

    def test_full_continuity(self):
        rows = data(census.PUBLIC / "routes.csv.gz")
        index = {
            (v["identity"], v["variant"], v["stage"], int(v["wave"])): v for v in rows
        }
        self.assertEqual(len(index), 570 * 6)
        self.assertEqual(
            Counter(
                v["role"]
                for (k, code, s, b), v in index.items()
                if b == 0 and s == "initial"
            ),
            {"base": 35, "subclass": 524, "build": 10, "replacement": 1},
        )
        main = {
            (r["identity"], int(r["wave"])): r
            for r in data(census.trial.PUBLIC / "approach.csv.gz")
            if r["arm"] == "paired"
        }
        for (k, code, s, b), v in index.items():
            ref = index["Ref", "", s, b]
            self.assertEqual(v["rankEligible"], "False")
            self.assertEqual(
                int(v["n"]),
                286 * (16 if s == "confirmation" else 1) * (2 if b == 0 else 1),
            )
            self.assertLessEqual(int(v["all"]), int(v["started"]))
            self.assertEqual(int(v["equal"]), int(v["recovered"]) * 3)
            self.assertEqual(int(v["lost"]), int(v["first"]) * 8 + int(v["recovered"]))
            if k in census.trial.approach.FIVE and s == "initial":
                for f in (
                    "door",
                    "usingTools",
                    "entered",
                    "won",
                    "all",
                    "afterAll",
                    "lost",
                    "equal",
                    "dead",
                    "withdrawAll",
                ):
                    self.assertEqual(v[f], main[k, b][f])
            for field in census.VARIABLES:
                self.assertEqual(v[field + "Reserve"], ref[field])
                self.assertAlmostEqual(
                    float(v[field + "Net"]),
                    float(
                        F(
                            int(v[field]) - int(ref[field]),
                            int(v["n"]) * census.scale(field),
                        )
                    ),
                )
                if s == "initial":
                    self.assertEqual(v[field + "SE"], "")
                else:
                    self.assertGreaterEqual(float(v[field + "SE"]), 0)
                if not b:
                    self.assertEqual(
                        int(v[field]),
                        sum(int(index[k, code, s, i][field]) for i in (1, 2)),
                    )

    def test_non_scoring_interventions(self):
        from strength.adventure import lily_spot as check

        check.audit()
        rows = data(check.PUBLIC / "choices.csv")
        views = {(v["identity"], int(v["wave"]), v["choice"]): v for v in rows}
        self.assertEqual(len(views), 36)
        for (k, b, mode), row in views.items():
            active = views[k, b, "active"]
            self.assertEqual(row["rankEligible"], "False")
            self.assertEqual(row["count"], active["count"])
            self.assertLessEqual(int(row["early"]), int(row["five"]))
            self.assertLessEqual(int(row["five"]), int(row["all"]))
            if not b:
                for q in (
                    "count",
                    "seconds",
                    "guide",
                    "saves",
                    "broken",
                    "mind",
                    "all",
                    "early",
                    "five",
                ):
                    self.assertEqual(
                        int(row[q]),
                        sum(int(views[k, batch, mode][q]) for batch in (1, 2)),
                    )
            if mode == "no-mind":
                self.assertEqual(int(row["mind"]), 0)
            if mode == "no-combination":
                self.assertEqual(
                    int(row["mind"]) + int(row["word"]) + int(row["guide"]), 0
                )
            if mode == "sustain":
                self.assertGreater(int(row["durationUses"]), 0)
                self.assertGreater(int(row["broken"]), 0)
                self.assertEqual(
                    int(row["guide"]) + int(row["durationUses"]), int(active["guide"])
                )
        self.assertLess(
            int(views[check.GLADIATOR, 0, "active"]["priorDoor"]),
            int(views[check.GLADIATOR, 0, "active"]["door"]),
        )

    def test_gladiator_source(self):
        hands = census.hands
        raw = {
            "level": 5,
            "cls": "Fighter",
            "trained": ["Athletics"],
            "skills": [3],
            "stat": [0, 4, 3, -1, 2, -1],
            "pb": 3,
            "publication": {"rules": [{"name": "Combat Theatrics", "kind": "trained"}]},
        }
        self.assertEqual(hands.apply_flair(hands.GLADIATOR, raw), 1)
        self.assertEqual(
            hands.apply_flair(hands.GLADIATOR, raw | {"stat": [0, 4, 3, -1, 2, 2]}), 2
        )
        self.assertEqual(hands.apply_flair("Fighter", raw), 0)
        self.assertRaises(
            ValueError, hands.apply_flair, hands.GLADIATOR, raw | {"skills": [4]}
        )
        self.assertRaises(
            ValueError, hands.apply_flair, hands.GLADIATOR, raw | {"level": 2}
        )

    def test_witness_windows(self):
        alert.audit()
        rows = data(alert.PUBLIC / "opportunity.csv.gz")
        cells = {
            (
                v["identity"],
                int(v["wave"]),
                v["approach"],
                v["part"],
                int(v["seconds"]),
            ): v
            for v in rows
        }
        self.assertEqual(len(rows), len(cells))
        base = {
            (r["identity"], int(r["wave"]), r["part"]): r
            for r in data(census.trial.PUBLIC / "confirmation.csv")
        }
        for (k, b, g, p, t), v in cells.items():
            self.assertEqual(v["rankEligible"], "False")
            self.assertLessEqual(int(v["awake"]), int(v["gone"]))
            self.assertLessEqual(int(v["removed"]), int(v["awake"]) * int(v["units"]))
            self.assertEqual(v["confirmed"], base[k, b, p]["value"])
            self.assertEqual(v["reserve"], base[k, b, p]["reference"])
            if t <= alert.LEADS[g] + 6:
                self.assertEqual(int(v["removed"]), 0)
            self.assertLessEqual(
                int(cells[k, b, "spoken", p, t]["removed"]),
                int(cells[k, b, "short", p, t]["removed"]),
            )
            if t:
                prev = cells[k, b, g, p, alert.TIMES[alert.TIMES.index(t) - 1]]
                self.assertLessEqual(int(prev["removed"]), int(v["removed"]))
            if b == 0:
                self.assertEqual(
                    int(v["removed"]),
                    sum(int(cells[k, i, g, p, t]["removed"]) for i in (1, 2)),
                )
