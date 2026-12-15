"""No free recovery, no extra punishment and no lost objective after a split."""

import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import attempt_score as score
from strength.adventure import grid_policy as grid

NAMES = ("one", "two", "three", "four")
CLOSED = score.Checkpoint(
    221,
    NAMES,
    tuple(
        score.Member(n, "room", 0, i > 0, i == 0, False, False)
        for i, n in enumerate(NAMES)
    ),
    True,
    False,
    False,
    False,
    False,
    None,
)
PENDING = score.Goal(0, 1, True)
DONE = score.Goal(1, 1, False)
MISSED = score.Goal(0, 0, False)


def award(at):
    return score.decide("2D", {"rescues": DONE, "vane": PENDING}, at)


class Attempt(unittest.TestCase):
    def test_current_and_longer_windows(self):
        stopped = award(CLOSED)
        self.assertEqual(stopped.state, "lost-control")
        self.assertEqual(stopped.settled, 65)
        self.assertEqual(stopped.extended, (65, 100))
        self.assertEqual(stopped.survival, (0, 25))
        open_case = award(replace(CLOSED, relief=True))
        self.assertIsNone(open_case.settled)
        self.assertEqual(
            score.pair(stopped, open_case),
            {"attempt": (-35, 0), "extended": (-35, 35), "survival": (-25, 25)},
        )

    def test_evidence_must_cover_former_allies_and_prior_payments(self):
        for name in ("wait", "ally", "effects", "relief", "contested"):
            for flag in (None, name != "contested"):
                with self.subTest(name=name, flag=flag):
                    current = award(replace(CLOSED, **{name: flag}))
                    self.assertEqual(current.attempt, (65, 100))
        self.assertEqual(award(replace(CLOSED, gap="time cap")).state, "unobserved")

    def test_not_every_casualty_is_out_of_play(self):
        first, *rest = CLOSED.members
        for change, state in (
            ({"stable": False}, "death-saves"),
            ({"stable": False, "hp": 1}, "availability-unknown"),
            (
                {
                    "stable": False,
                    "hp": 1,
                    "able": True,
                    "location": "outside",
                    "safe": True,
                },
                "active",
            ),
            ({"able": None}, "availability-unknown"),
        ):
            team = (replace(first, **change), *rest)
            current = award(replace(CLOSED, members=team))
            self.assertEqual(current.state, state)
            self.assertIsNone(current.settled)

    def test_party_dead_does_not_end_autonomous_evacuation(self):
        at = replace(
            CLOSED,
            members=tuple(replace(t, dead=True, stable=False) for t in CLOSED.members),
        )
        goals = {
            "relic": DONE,
            "evacuations": score.Goal(F(1, 8), F(6, 8), False),
            "approach": PENDING,
        }
        x = score.decide("2A", goals, at)
        self.assertEqual(x.state, "party-dead")
        self.assertEqual(x.survival, (0, 0))
        self.assertEqual(x.attempt, (45 + F(45, 8), 45 + F(270, 8)))
        self.assertEqual(x.extended[1], x.attempt[1] + 10)
        self.assertEqual(award(replace(at, effects=True)).attempt, (65, 100))

    def test_no_new_weights(self):
        self.assertEqual(
            (len(score.TARGETS), sum(map(len, score.TARGETS.values()))), (23, 55)
        )
        for card, terms in score.TARGETS.items():
            self.assertEqual(
                score.decide(card, dict.fromkeys(terms, DONE), CLOSED).settled, 100
            )
            self.assertEqual(
                score.decide(card, dict.fromkeys(terms, MISSED), CLOSED).settled, 0
            )
            self.assertIsNone(
                score.decide(
                    card, dict.fromkeys(terms, PENDING), replace(CLOSED, gap="clock")
                ).settled
            )
        x = score.decide(
            "4D", {"workshop": MISSED, "mage": MISSED, "retreat": DONE}, CLOSED
        )
        self.assertEqual(x.settled, F(85, 2))
        with self.assertRaises(ValueError):
            score.pair(x, award(CLOSED))

    def test_missing_and_contradictory_claims(self):
        with self.assertRaises(ValueError):
            replace(CLOSED, members=CLOSED.members[:-1])
        with self.assertRaises(ValueError):
            replace(CLOSED, members=(CLOSED.members[0],) * 4)
        with self.assertRaises(ValueError):
            replace(CLOSED, gap="")
        with self.assertRaises(ValueError):
            replace(CLOSED, ally=1)
        with self.assertRaises(ValueError):
            replace(CLOSED.members[0], dead=True)
        with self.assertRaises(ValueError):
            replace(CLOSED.members[1], safe=True)
        with self.assertRaises(ValueError):
            replace(CLOSED.members[0], able=True)
        with self.assertRaises(ValueError):
            score.decide("2D", {"rescues": DONE}, CLOSED)
        with self.assertRaises(ValueError):
            score.Goal(0, 0, True)
        with self.assertRaises(ValueError):
            score.Goal(0, 1.0, False)

    def test_whole_distance_comparison(self):
        batches = {k: {1: True, 2: True} for k in grid.MODES}
        seen = []

        def read(mode, i, value):
            seen.append((mode, i))
            grid.consistent(i != 1 or mode != "square", "wrong passenger range")

        selected = grid.choose(batches, read)
        self.assertEqual(len(seen), 4)
        self.assertEqual(selected["primary"], "alternating")
        self.assertEqual(list(selected["quarantined"]), ["square"])
        with self.assertRaises(grid.RangeConflict):
            grid.choose(batches, lambda *_: grid.consistent(False, "shared error"))
        with self.assertRaises(ValueError):
            grid.choose(batches, lambda *_: replace(CLOSED, effects=1))
