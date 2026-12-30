import copy
import json
import tempfile
import unittest
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import aid_checks as audit
from strength.adventure import aid_continuation as follow
from strength.adventure import aid_edition as edition
from strength.adventure import aid_horizon as roads
from strength.adventure import aid_relay as relay
from strength.adventure import aid_report as report
from strength.adventure import aid_roles as roles
from strength.adventure import aid_trials as trials
from strength.adventure.field_challenges import Check
from strength.adventure.response_value import (
    Action,
    Point,
    Trigger,
    causes,
    layouts,
    paired,
    reading,
    weights,
)


class ResponseValue(unittest.TestCase):
    def test_a_failed_request_needs_an_explicit_rule(self):
        source = Action("pc", "rally", Point(8, 1), False)
        answer = Action("villager", "volunteer", Point(8, 2))

        def links(response, attempt=source):
            return causes(["pc"], audit.RULES, [attempt], response)

        self.assertEqual((source,), links(answer))
        self.assertFalse(links(Action("v", "water", Point(10, 3))))
        self.assertFalse(links(Action("v", "volunteer", Point(8, 0))))
        self.assertFalse(links(answer, Action("outsider", "rally", Point(1, 0), True)))
        self.assertFalse(links(answer, Action("pc", "rain", Point(1, 0), paid=False)))
        self.assertTrue(links(answer, Action("pc", "rain", Point(1, 0), paid=True)))
        self.assertFalse(causes(["pc"], [], [source], answer))
        with self.assertRaises(ValueError):
            Trigger("", "rally", "volunteer", "attempt")
        with self.assertRaises(ValueError):
            Trigger("chapter", "rally", "water", "fail-forward")

    def test_every_contract_preserves_its_denominator(self):
        self.assertEqual(23, len(layouts()))
        for (day, level), parts in layouts().items():
            lvl = level or {"1": 3, "2": 10, "3": 12, "4": 19}[day[0]]
            full = reading(day, lvl, 1, "shared", dict.fromkeys(dict(parts), True))
            unresolved = reading(day, lvl, 1, "shared", dict.fromkeys(dict(parts)))
            self.assertEqual((1, 1), (full.low, full.high))
            self.assertEqual((0, 1), (unresolved.low, unresolved.high))
            self.assertEqual(paired([full], [full])["bounds"]["tie"], 1)
            self.assertEqual(paired([unresolved], [unresolved])["bounds"]["open"], 1)
        self.assertEqual(weights("4C", 19)["main/1000"], F(45, 100000))
        self.assertEqual(weights("4E", 20), {"banishment": 1})
        with self.assertRaises(ValueError):
            weights("4E", 16)

    def test_ties_unknowns_and_losses(self):
        def result(v, n=1, c="same"):
            return reading(
                "2D",
                10,
                n,
                c,
                {"rescues/1": True, "rescues/2": True, "rescues/3": True, "vane": v},
            )

        self.assertEqual(result(None).low, F(13, 20))
        a = paired([result(None)], [result(True)])
        self.assertEqual((a["bounds"]["low"], a["bounds"]["high"]), ("0", "7/20"))
        self.assertEqual(a["parts"]["rescues/1"]["both_yes"], 1)
        self.assertEqual(
            paired([result(True)], [result(False)])["bounds"]["low"], "-7/20"
        )
        with self.assertRaises(ValueError):
            paired([result(True)], [result(False, 2)])
        with self.assertRaises(ValueError):
            paired([result(True)], [result(True, 1, "easy")])
        with self.assertRaises(ValueError):
            paired([result(True)] * 2, [result(None)])
        with self.assertRaises(ValueError):
            result(1)
        with self.assertRaises(ValueError):
            reading("2D", 10, 1, "same", {"vane": True})

    def test_choice_does_not_read_difficulty(self):
        other = (Check(2), Check(2))
        team = (
            (Check(9), Check(5)),
            (Check(4, 10, False, True), Check(0)),
            other,
            other,
        )
        self.assertEqual(roles.speaker(team, "mean")[0], 0)
        self.assertEqual(roles.speaker(team, "floor")[0], 1)
        self.assertEqual(roles.one(team, "mean")[0], F(9, 10))
        self.assertEqual(roles.one(team, "floor")[0], 1)
        self.assertEqual(roles.one((other,) * 4, "mean")[0], F(11, 20))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = report.verify()
        cls.rows = report.unpack(report.PUBLIC)
        cls.by_id = {
            (name, row["label"], row["seed"]): row
            for name, rows in cls.rows.items()
            for row in rows
        }

    def test_shared_result_and_payment(self):
        self.assertEqual(self.data["runs"], 6848)
        self.assertEqual(self.data["openingReplay"], 576)
        self.assertEqual(self.data["gate"]["sameRescued"], 30)
        self.assertEqual(self.data["gate"]["donorWithdrawal"], 0)
        self.assertEqual(self.data["gate"]["lowWithdrawal"], 11)
        r = self.data["scenes"]["after/closing"]
        self.assertEqual(r["paired"]["bounds"]["tie"], 128)
        self.assertEqual(r["differences"]["bothFailedAllSafe"], 12)
        self.assertEqual(r["differences"]["sameDeliveryNoClericSlot"], 44)
        self.assertEqual(r["differences"]["differentExitTimes"], 0)
        self.assertEqual(
            self.data["scenes"]["after/hold"]["paired"]["bounds"]["open"], 56
        )
        self.assertEqual(
            self.data["scenes"]["delegate/outside"]["differences"]["bothPassed"], 128
        )
        self.assertEqual(
            self.data["scenes"]["seat/reserve-wizard"]["differences"][
                "sameDeliveryChangedCaster"
            ],
            128,
        )

    def test_forged_records(self):
        original = self.by_id["after-Ref", "closing", 1535020]
        self.assertEqual(original["witness"]["checks"], [[2, 1, 2]])
        self.assertEqual(original["arrived"], [8, 10, 16])
        for edit in (
            lambda r: r["witness"]["exits"].__setitem__(0, None),
            lambda r: r["witness"]["stocks"].update(warlock=[0, 0, 0, 0, 2]),
            lambda r: r["witness"]["spells"].pop(0),
            lambda r: r["flow"][0].update(passed=True),
            lambda r: r["flow"][0].update(id="rogue"),
            lambda r: r["installed"].__setitem__(0, 61200),
        ):
            row = copy.deepcopy(original)
            edit(row)
            with self.assertRaises(ValueError):
                audit.fire(row, "after", "Ref")

    def test_no_false_rescue_or_permission(self):
        scenes = self.data["scenes"]
        for case in follow.EXCEPTIONS:
            self.assertEqual(scenes["after/" + case]["Ref"]["people"], 0)
        self.assertEqual(scenes["after/declined-skip"]["Ref"]["installedOne"], 32)
        self.assertEqual(scenes["after/declined-ready"]["Ref"]["complete"], 32)
        self.assertEqual(scenes["after/declined-ready-rest"]["Ref"]["complete"], 0)
        self.assertEqual(
            scenes["road/locks-carried-rest-map"]["paired"]["bounds"]["tie"], 32
        )
        self.assertEqual(
            scenes["road/locks-carried-skip-map"]["paired"]["bounds"]["low"], "7/20"
        )
        for suffix in ("blocked", "rockfall", "missing"):
            self.assertEqual(scenes["grid/locks-" + suffix]["Warlock"]["complete"], 0)
        self.assertEqual(scenes["grid/locks-clear"]["paired"]["bounds"]["up"], 32)
        self.assertEqual(scenes["view/locks-clear"]["paired"]["bounds"]["up"], 0)
        row = copy.deepcopy(self.by_id["grid-Warlock", "locks-clear", roads.FIRST[0]])
        row["relay"]["at"] = row["relay"]["pictureAt"]
        job = next(q for q in relay.requests() if q["label"] == "locks-clear")
        with self.assertRaises(ValueError):
            audit.route(row, job, "grid")

    def test_cold_actor_and_continuations(self):
        manifest = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            native, built = edition.build(root)
            self.assertEqual(native.name, manifest["first"]["native"])
            for (mode, arm), folder in built.items():
                self.assertEqual(
                    folder.name, manifest["first"]["cases"][mode + "-" + arm]["edition"]
                )
            for arm in edition.ARMS:
                seat = built["seat", arm]
                child = follow.extend(root, seat, arm)
                self.assertEqual(
                    child.name, manifest["continuation"]["cases"][arm]["edition"]
                )
                entries = [
                    ("seat", seat, trials.schedule()["seat"], "outside", 1535020),
                    ("after", child, follow.requests(), "closing", 1535020),
                    (
                        "after",
                        child,
                        follow.requests(),
                        "declined-ready",
                        trials.EXTRA[0],
                    ),
                ]
                for mode in relay.MODES:
                    f = relay.branch(root, seat, mode)
                    self.assertEqual(
                        f.name, manifest["relay"]["cases"][mode + "-" + arm]["edition"]
                    )
                    entries.append(
                        (mode, f, relay.requests(), "locks-clear", roads.FIRST[0])
                    )
                for mode, f, jobs, label, seed in entries:
                    (q,) = [
                        q
                        for q in jobs
                        if q["label"] == label and q["world"]["seed"] == seed
                    ]
                    (r,) = edition.study.trials.one(f, [q])
                    self.assertEqual(r, self.by_id[mode + "-" + arm, label, seed])
