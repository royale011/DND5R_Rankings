import unittest
from collections import Counter
from dataclasses import replace

from strength.adventure.rescue_episode import (
    Channel,
    Check,
    Episode,
    Limit,
    State,
    Verdict,
    assess,
    task,
)

from strength.adventure import episode_examples, grid_policy, intervention_results
from strength.adventure import mount_passage as move
from strength.adventure import patrol_episode as patrol
from strength.adventure import patrol_episode_report as report
from strength.adventure.rescue_window import Checkpoint, Rescue


class Conditions(unittest.TestCase):
    def setUp(self):
        self.done = tuple(
            Check(c, State.EXHAUSTED, "verified for this route") for c in Channel
        )
        self.effort = Episode(
            "trail", "Yaris", 9, self.done, True, "active opposition controls road"
        )
        self.wait = Checkpoint("trail", 9, ("Yaris",), 0, 1, 0, 0, 0)

    def test_stopped_is_not_a_death(self):
        outcome = assess(Rescue(self.wait), (self.effort,))
        self.assertIs(outcome["Yaris"], Verdict.ENDED)
        self.assertEqual(task(outcome), {"Yaris": False})
        self.assertEqual(self.wait.status().open, 1)
        self.assertEqual(self.wait.status().dead, 0)
        death = replace(self.wait, stable=0, dead=1)
        live = replace(
            self.effort, checks=(Check(Channel.TEAM, State.POSSIBLE, "paid revival"),)
        )
        self.assertEqual(task(assess(Rescue(death), (live,))), {"Yaris": None})

    def test_not_just_a_clock_or_a_missing_script(self):
        for v in (
            replace(self.effort, complete=False),
            replace(self.effort, interrupted=None),
            replace(self.effort, checks=self.done[:-1]),
            replace(
                self.effort,
                checks=(
                    *self.done,
                    Check(Channel.TEAM, State.GAP, "third helper missing"),
                ),
            ),
        ):
            self.assertIs(v.decide(), Verdict.UNKNOWN)
        for c in Channel:
            v = replace(
                self.effort,
                checks=(*self.done, Check(c, State.STARTED, "still on the way", 11)),
            )
            self.assertIs(v.decide(), Verdict.CONTINUE)

    def test_inclusive_expiry_and_unknown_arrival(self):
        test = replace(
            self.effort,
            limit=Limit(11, True, "actual deadline"),
            checks=(
                *self.done,
                Check(Channel.INCOMING, State.STARTED, "promised arrival", 11),
            ),
        )
        self.assertIs(test.decide(), Verdict.CONTINUE)
        strict = replace(test, limit=Limit(11, False, "before curfew"))
        self.assertIs(strict.decide(), Verdict.ENDED)
        self.assertIs(
            replace(
                strict,
                checks=(*self.done, Check(Channel.RETURN, State.POSSIBLE, "not timed")),
            ).decide(),
            Verdict.CONTINUE,
        )
        self.assertIs(replace(strict, tick=11).decide(achieved_at=11), Verdict.EXPIRED)
        self.assertIs(replace(test, tick=11).decide(achieved_at=11), Verdict.RESCUED)
        self.assertIs(
            replace(strict, tick=11, complete=False).decide(), Verdict.UNKNOWN
        )
        self.assertIs(replace(strict, tick=11).decide(achieved_at=10), Verdict.RESCUED)
        proof = replace(self.effort, explicit_failure="text ended the attempt")
        self.assertIs(proof.decide(), Verdict.RULED_OUT)
        with self.assertRaises(ValueError):
            proof.decide(achieved_at=9)

    def test_receipt_and_later_obligation_differ(self):
        first = replace(self.wait, arrived_safe=1)
        casualty = replace(self.wait, tick=12, stable=0, dead=1)
        case = Rescue(first, casualty)
        later = replace(self.effort, tick=12, limit=Limit(10, True, "promised escort"))
        self.assertEqual(task(assess(case, (later,))), {"Yaris": True})
        self.assertEqual(task(assess(case, (later,), escort=(0, 0))), {"Yaris": False})
        self.assertEqual(
            task(assess(Rescue(first), (self.effort,), escort=(0, 0))), {"Yaris": False}
        )
        continuous = replace(self.effort, interrupted=None)
        self.assertEqual(
            task(assess(Rescue(first), (continuous,), escort=(0, 0))), {"Yaris": None}
        )
        self.assertEqual(
            task(
                assess(
                    Rescue(first, replace(first, tick=12)),
                    (replace(later, limit=None),),
                    escort=(1, 1),
                )
            ),
            {"Yaris": True},
        )

    def test_no_mixed_routes_or_identities(self):
        for replacement in ({"beneficiary": "other"}, {"route": "fort"}, {"tick": 10}):
            with self.assertRaises(ValueError):
                assess(Rescue(self.wait), (replace(self.effort, **replacement),))
        with self.assertRaises(ValueError):
            replace(
                self.effort, checks=(Check(Channel.TEAM, State.POSSIBLE, "earlier", 8),)
            )
        with self.assertRaises(ValueError):
            Check(Channel.SELF, State.GAP, "", 9)
        with self.assertRaises(ValueError):
            self.effort.decide(achieved_at=10)
        with self.assertRaises(ValueError):
            assess(Rescue(self.wait), (self.effort,), escort=(2, 2))

    def test_each_beneficiary_is_separate(self):
        cut = Checkpoint(
            "trail",
            9,
            ("Yaris", "Tilda", "Ezkaar"),
            1,
            6,
            0,
            7,
            0,
            ongoing=2,
            pursuit=4,
        )
        rows = (
            self.effort,
            replace(self.effort, beneficiary="Tilda"),
            replace(
                self.effort,
                beneficiary="Ezkaar",
                checks=(Check(Channel.ALLY, State.POSSIBLE, "witnessed"),),
            ),
        )
        self.assertEqual(
            task(assess(Rescue(cut), rows)),
            {"Yaris": True, "Tilda": False, "Ezkaar": None},
        )

    def test_only_original_crew(self):
        self.assertEqual(
            patrol.incomplete_support(
                "Ref", ("Monk", "Paladin", "Fighter"), mounted=True
            ),
            (),
        )
        self.assertIn(
            "Find Steed",
            patrol.incomplete_support(
                "Paladin", ("Monk", "Paladin", "Fighter"), mounted=True
            ),
        )
        self.assertIn(
            "Find Familiar",
            patrol.incomplete_support(
                "Ref", ("Warlock", "Paladin", "Fighter"), mounted=True
            ),
        )
        self.assertEqual(patrol.choices("location-or-timing"), ())
        self.assertEqual(len(patrol.choices("vanished")), len(Channel))

    def test_a_later_collapse_needs_a_new_witness(self):
        with self.assertRaises(ValueError):
            report.final_point([None] * 11, (None, ("incapacitated", ())))
        with self.assertRaises(ValueError):
            patrol.shut(None, [9], 1, "cross", None, broader=False)
        self.assertIsNone(report.final_point([], (None, ("cleared", ()))))

    def test_hold_as_unknown_even_if_contact_helped(self):
        item = intervention_results.measure(
            Counter(conflict=1), None, changed=False, contact=None
        )
        self.assertEqual((item["low"], item["high"], item["open"]), (0, 12, 4))
        with self.assertRaises(ValueError):
            intervention_results.measure(
                Counter(conflict=1), Counter(), changed=True, contact=None
            )


class Paths(unittest.TestCase):
    def test_friend_is_passable_not_a_healing_position(self):
        goal = (0, 66)
        line = frozenset(p for p in move.floor if p[1] == 62)
        for mode in grid_policy.MODES:
            group = line | {goal}
            plan = move.route(mode, goal, group, frozenset(), True)
            self.assertIsNotNone(plan)
            move.audit(mode, goal, group, frozenset(), plan)
            self.assertIsNone(move.route(mode, goal, frozenset({goal}), line, True))
            with self.assertRaises(ValueError):
                move.audit(mode, goal, group | {plan[0][plan[1]]}, frozenset(), plan)
            with self.assertRaises(ValueError):
                move.audit(mode, goal, frozenset({goal}), line, plan)

    def test_one_way_is_a_different_exposure(self):
        goal = (3, 72)
        for mode in grid_policy.MODES:
            args = mode, goal, frozenset({goal}), frozenset()
            self.assertIsNone(move.route(*args, True))
            plan = move.route(*args, False)
            self.assertNotEqual(plan[0][0], plan[0][-1])
            move.audit(*args, plan)

    def test_geometry_controls_do_not_choose_per_result(self):
        goal = (0, 66)
        group = frozenset({goal})
        routes = {}
        for mode in grid_policy.MODES:
            routes[mode] = {1: move.route(mode, goal, group, frozenset(), True)}

        def audit(g, _key, x):
            move.audit(g, goal, group, frozenset(), x)

        self.assertEqual(grid_policy.choose(routes, audit)["primary"], "square")
        self.assertEqual(routes["alternating"][1][2], 45)
        for key in grid_policy.MODES:
            p, i, n, t = routes[key][1]
            routes[key][1] = (p, i, n - 5, t)
            if key == "square":
                self.assertEqual(
                    grid_policy.choose(routes, audit)["primary"], "alternating"
                )
            else:
                with self.assertRaises(grid_policy.RangeConflict):
                    grid_policy.choose(routes, audit)

    def test_town_wait_does_not_excuse_missing_walk(self):
        raw = episode_examples.data(episode_examples.town.PUBLIC / "patients.csv")[0]
        self.assertEqual(episode_examples.walk(raw), Verdict.RESCUED)
        for name, bad in (
            ("begin", "0"),
            ("burning", "1"),
            ("path", "[]"),
            ("finish", raw["begin"]),
        ):
            with self.assertRaises(ValueError):
                episode_examples.walk(raw | {name: bad})


class Published(unittest.TestCase):
    def test_scene_specific_sources(self):
        self.assertEqual(episode_examples.verify(), 8)

    def test_patrol_and_station(self):
        self.assertEqual(report.verify(), 1230)
        self.assertEqual(intervention_results.verify(), 738)
