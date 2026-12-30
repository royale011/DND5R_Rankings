import copy
import json
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from strength.adventure import aid_edition as aid
from strength.adventure import course_edition as edition
from strength.adventure import course_evidence as checks
from strength.adventure import course_report as report
from strength.adventure import course_roster as roster
from strength.adventure import course_trials as trial
from strength.adventure import return_clock as timing
from strength.adventure import return_readings as clocks


class CourseDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        cls.raw = report.open_series(report.PUBLIC)
        cls.results = report.verify()
        cls.one = {
            r["label"]: r for r in cls.raw["Warlock"] if r["seed"] == trial.SEEDS[0]
        }
        cls.q = {q["label"]: q for q in trial.cases(trial.SEEDS[0])}

    def test_inputs_are_complete_and_canonical(self):
        self.assertEqual(self.results["records"], 4896)
        self.assertFalse(self.results["rankEligible"])
        self.assertEqual(sum(map(len, self.raw.values())), 4896)
        for name, body in zip(
            ("episodes.jsonl", "facts.jsonl"), report.pack(self.raw), strict=True
        ):
            self.assertEqual(body, (report.PUBLIC / name).read_bytes())
        self.assertEqual(len(checks.vectors()), 33)
        self.assertEqual(list(map(sum, zip(*checks.vectors()))), [-215, -380, 0])

    def test_knowledge_is_separate_from_status_and_payment(self):
        row = self.one["active"]
        self.assertEqual(row["route"]["message"]["count"], 33)
        self.assertEqual(row["route"]["pledge"], True)
        self.assertEqual(row["witness"]["offers"][0][-1], None)
        self.assertEqual(self.one["no-consult"]["route"]["pledge"], None)
        self.assertEqual(self.one["unavailable"]["witness"]["book"][-1][1], None)
        self.assertEqual(self.one["no-rest"]["witness"]["rest"], None)
        for key in ("private", "lost-1", "lost-13", "lost-33", "no-report"):
            x = self.one[key]
            self.assertEqual(x["route"]["picture"], row["route"]["picture"])
            self.assertIsNone(x["route"]["message"])
            self.assertEqual(x["route"]["transits"], [])
            self.assertIsNotNone(x["installed"][0])
            self.assertIsNone(x["installed"][1])
        self.assertIsNone(self.one["unknown"]["vane"])
        self.assertIsNone(self.one["observed-risk"]["vane"])
        self.assertEqual(
            self.results["pilot"]["unknown"]["paired"]["bounds"]["high"], "7/20"
        )

    def test_reject_forged_or_postdated_evidence(self):
        def damage(row):
            row["route"]["transits"][0]["damage"][0] = 0

        for label, edit in [
            ("active", lambda r: r["route"]["message"].update(recipient="cleric")),
            ("active", lambda r: r["route"]["message"].update(origin="square")),
            (
                "active",
                lambda r: r["route"]["message"].update(received=r["route"]["picture"]),
            ),
            ("active", lambda r: r["route"]["log"][4].update(at=61200)),
            ("active", lambda r: r["route"]["log"][1].update(vector=[20, 0, 0])),
            (
                "active",
                lambda r: r["route"]["log"][1].update(id=r["route"]["log"][0]["id"]),
            ),
            ("lost-13", lambda r: r["route"]["log"][12].update(vector=[1, 2, 3])),
            (
                "no-report",
                lambda r: r["route"].update(
                    message=self.one["active"]["route"]["message"]
                ),
            ),
            ("changed", damage),
            ("changed", lambda r: r["witness"]["crew"][1].__setitem__(3, 73)),
            ("obstructed", lambda r: r["route"]["log"][-1].update(blocked=False)),
        ]:
            with self.subTest(label):
                r = copy.deepcopy(self.one[label])
                edit(r)
                with self.assertRaises(ValueError):
                    checks.validate(r, self.q[label], "Warlock")

    def test_no_hidden_outcome_before_committing(self):
        early = self.one["active"]["route"]
        changed = self.one["changed"]["route"]
        self.assertEqual(early["throughPayment"], changed["throughPayment"])
        self.assertEqual(len(changed["transits"]), 1)
        self.assertEqual(self.one["changed"]["witness"]["stocks"]["warlock"][-1], 1)
        self.assertEqual(self.one["occupied"]["route"]["transits"], [])
        self.assertEqual(self.one["occupied"]["witness"]["stocks"]["warlock"][-1], 2)
        self.assertEqual(
            self.one["occupied"]["route"]["throughLast"], early["throughLast"]
        )

    def test_joint_role_and_weighted_alternatives(self):
        stats = self.results["panel"]
        self.assertEqual(
            (
                stats["subjects"],
                stats["selections"],
                stats["pending"],
                stats["pendingSelections"],
            ),
            (29, 149, 541, 3275),
        )
        self.assertEqual(
            [stats["plans"][k]["fullSubjects"] for k in roster.POLICIES], [17, 1, 29, 1]
        )
        keys = {
            r["route"]["assignment"]["identity"]: r
            for pack in self.index["registry"]["packs"]
            for r in self.raw[pack["edition"]]
            if r["label"] == "active"
        }
        for identity, eye, door in [
            ("Cleric/Light Domain/XPHB", "warlock", "wizard"),
            ("Cleric/Trickery Domain/XPHB", "wizard", "warlock"),
            ("Sorcerer/Draconic Sorcery/XPHB", "warlock", "warlock"),
        ]:
            row = keys[identity]
            self.assertEqual(
                [
                    e[0]
                    for e in row["witness"]["spells"]
                    if e[1] != "Create or Destroy Water"
                ],
                [eye, door, door],
            )
            self.assertTrue(row["vane"])
        self.assertFalse(keys["Ref"]["vane"])
        self.assertEqual(
            Fraction(self.results["pilot"]["active"]["paired"]["bounds"]["low"]),
            Fraction(7, 20),
        )
        self.assertEqual(
            self.results["pilot"]["keep-door"]["paired"]["bounds"]["tie"], 32
        )

    def test_clock_requires_both_real_items_and_later_delivery(self):
        scores = self.results["clock"]
        self.assertEqual(scores["four"]["installed"]["Warlock"], 0)
        self.assertEqual(scores["four"]["departed"]["Warlock"], 16)
        self.assertEqual(scores["four"]["departed"]["Ref"], 0)
        self.assertEqual(scores["four-standard"]["departed"]["Ref"], 16)
        self.assertEqual(scores["four-skip"]["held"]["Ref"], 0)
        self.assertEqual(scores["one-second"]["departed"]["Warlock"], 16)
        self.assertEqual(scores["exact"]["departed"]["Warlock"], 0)
        self.assertEqual(scores["at-hoard"]["held"]["Warlock"], 16)
        self.assertEqual(scores["at-hoard"]["departed"]["Warlock"], 0)
        q = next(x for x in timing.requests() if x["label"] == "four")
        a, b = [r for r in self.raw["deadline-Warlock"] if r["label"] == "four"][:2]
        for edit in (
            lambda r: r["clock"].update(firstActions="other"),
            lambda r: r["clock"]["items"][1]["receipt"].pop(),
            lambda r: r["clock"]["items"][1].update(home=61000),
            lambda r: r["clock"].update(leaving=61199),
        ):
            changed = copy.deepcopy(b)
            edit(changed)
            with self.assertRaises(ValueError):
                clocks.compare_pair(a, changed, q, "Warlock")

    def test_cold_course_and_clock_receipts(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            builds = edition.cold(work)
            for arm, pack in builds.items():
                self.assertEqual(pack.name, self.index["fixed"]["arms"][arm]["folder"])
                rows = aid.study.trials.one(
                    pack, [self.q[k] for k in ("active", "lost-13", "changed")]
                )
                for row in rows:
                    self.assertEqual(
                        row,
                        next(r for r in self.raw[arm] if r["label"] == row["label"]),
                    )
                arrival = timing.branch(work, work, arm)
                self.assertEqual(
                    arrival.name, self.index["deadlines"]["arms"][arm]["edition"]
                )
                jobs = [q for q in timing.requests() if q["label"] == "four"][:2]
                runs = aid.study.trials.one(arrival, jobs)
                self.assertEqual(
                    runs,
                    [r for r in self.raw["deadline-" + arm] if r["label"] == "four"][
                        :2
                    ],
                )
