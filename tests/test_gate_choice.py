import subprocess
from collections import Counter
from pathlib import Path
from unittest import TestCase

from strength.adventure import gate_choice as trial
from strength.adventure.captive_report import data


class Decisions(TestCase):
    def test_eligibility(self):
        subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                str(Path(__file__).with_name("adventure-gate-choice.test.mjs")),
            ],
            check=True,
        )
        self.assertRaises(ValueError, trial.assess, [])
        self.assertEqual(len(trial.selection()), 16)

    def test_counterfactuals(self):
        trial.build()
        rows = data(trial.PUBLIC / "cases.csv")
        counts = Counter((v["arm"], v["version"], v["pace"], v["seed"]) for v in rows)
        self.assertEqual(set(counts.values()), {4})
        self.assertEqual(len(counts), 16)
        for q in data(trial.PUBLIC / "summary.csv"):
            cohort = [u for u in rows if u["option"] == q["option"]]
            self.assertEqual(len(cohort), 16)
            for k in (
                "entry",
                "out",
                "approach",
                "stop",
                "tried",
                "treated",
                "helped",
                "departed",
                "deaths",
            ):
                self.assertEqual(int(q[k]), sum(int(x[k]) for x in cohort))
        self.assertTrue(all(v["rankEligible"] == "False" for v in rows))
        self.assertEqual(
            sum(int(v["entry"]) for v in rows if v["option"] == "previous"), 16
        )

    def test_count_actual_departures_before_team_objective(self):
        raw = data(trial.PUBLIC / "all.csv.gz")
        self.assertEqual(len(raw), 948)
        for option in trial.OPTIONS:
            people = next(
                t for t in data(trial.PUBLIC / "people.csv") if t["option"] == option
            )
            rows = [t for t in raw if t["option"] == option]
            self.assertEqual(len(rows), 237)
            for t in rows:
                self.assertEqual(
                    sum(int(t[k]) for k in ("departed", "dead", "uncertain")), 4
                )
                self.assertLessEqual(int(t["task"]), int(t["departed"]))
                self.assertLessEqual(int(t["carried"]), int(t["recovered"]))
            for k in (
                "entry",
                "out",
                "departed",
                "dead",
                "uncertain",
                "carried",
                "task",
                "recovered",
            ):
                self.assertEqual(sum(int(t[k]) for t in rows), int(people[k]))
            self.assertGreater(int(people["departed"]), int(people["task"]))
        rosters = data(trial.PUBLIC / "parties.csv")
        self.assertEqual(len(rosters), 32)
        for q in rosters:
            self.assertEqual(int(q["n"]), 64)
            self.assertTrue(0 <= int(q["known"]) <= int(q["possible"]) <= 128)
            self.assertEqual(q["rankEligible"], "False")
