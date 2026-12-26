"""Schedule validation applies before reading evidence, including alternate chapter starts."""

import unittest
from collections import Counter
from fractions import Fraction as F

from strength.adventure import assessment_scope as checker
from strength.adventure import continuity_start as day
from strength.adventure import mission_registry as mission
from strength.adventure import sanctuary_branch as ambush
from strength.adventure.validation import digest


class Targets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entries = mission.targets()

    def test_ledger(self):
        self.assertEqual(
            checker.run(),
            {
                "selection.csv": 53,
                "summary.csv": 12,
                "verification.csv": 262,
                "decisions.csv": 12,
                "earlier.csv": 216,
                "limits.csv": 20,
            },
        )
        self.assertEqual(
            Counter(t.kind for t in self.entries.values()),
            Counter(registered=28, pilot=2, pending=23),
        )
        self.assertEqual(sum(len(t.parts) for t in self.entries.values()), 1085)

    def test_actual_target(self):
        self.assertEqual(
            mission.current(1, "1A").value({"cargo": True, "guide": None}),
            mission.Span(F(3, 4), 1),
        )
        self.assertRaises(ValueError, mission.current, 20, "1A")
        self.assertRaises(ValueError, mission.current, True, "1A")
        self.assertRaises(ValueError, mission.current, 13, "dynasty")
        self.assertRaises(ValueError, mission.current, 13, "censer")
        self.assertRaises(ValueError, mission.current, 16, "4E")
        self.assertEqual(
            len({mission.current(level, "4E").signature for level in range(17, 21)}), 4
        )
        self.assertRaises(
            ValueError, mission.current(19, "4E").value, {"banishment": True}
        )
        self.assertRaises(ValueError, mission.budget, 17, "4E", 16)
        for k in (1, 2):
            self.assertEqual(
                dict(mission.current(k, "1B").parts)["supplies"], F(13, 40)
            )
        self.assertEqual(len(mission.current(17, "4C").parts), 1002)
        self.assertEqual(
            dict(mission.current(17, "4C").parts)["main/1000"], F(9, 20000)
        )

    def test_untested_is_not_unknown(self):
        for v in self.entries.values():
            if v.kind != "pending":
                continue
            self.assertRaises(ValueError, v.value, {"victory": None})
            self.assertRaises(ValueError, v.value, {})
        x = mission.current(13, "colossus")
        self.assertIn("返回印记城", x.goal)
        for r in ({"acquired": True}, {"escaped": True}, {"delivery": 1}, {}):
            self.assertRaises(ValueError, x.value, r)
        self.assertEqual(x.value({"delivery": True}), mission.Span.point(1))
        self.assertEqual(x.value({"delivery": None}), mission.Span(0, 1))
        x = mission.current(13, "pyarados")
        for yes, complete, want in (
            (False, True, F(3, 4)),
            (True, True, 1),
            (True, False, F(1, 4)),
        ):
            v = {"Yaris": yes, "Tilda": yes, "Ezkaar": yes}
            v["alliance-and-stone"] = complete
            self.assertEqual(x.value(v), mission.Span.point(want))
        v["Yaris"] = None
        self.assertEqual(x.value(v), mission.Span(F(1, 6), F(1, 4)))
        self.assertRaises(ValueError, x.value, dict(v, withdrawal=True))


class Crossings(unittest.TestCase):
    def test_defending_and_chasing_are_alternatives(self):
        self.assertEqual(len(ambush.checked()), 12)
        win = ambush.Sanctuary(False, None, True, True, True, False)
        self.assertIsNone(win.measure())
        self.assertEqual(win.measure(True), mission.Span.point(F(7, 10)))
        self.assertIsNone(
            ambush.Sanctuary(False, None, False, True, False, True).measure(True)
        )
        self.assertIsNone(
            ambush.Sanctuary(False, None, True, True, False, True).measure(True)
        )
        self.assertIsNone(
            ambush.Sanctuary(False, None, True, False, True, True).measure(True)
        )
        self.assertIsNone(ambush.connect(win, previous=None, received=None))
        self.assertRaises(
            ValueError, ambush.Sanctuary, False, True, True, True, True, True
        )
        self.assertRaises(
            ValueError, ambush.Sanctuary, True, None, False, True, False, False
        )
        self.assertRaises(
            ValueError, ambush.Sanctuary, None, None, True, True, False, 1
        )
        self.assertRaises(
            ValueError, ambush.connect, win, previous=object(), received={}
        )

    def test_actual_travel(self):
        v = ambush.Sanctuary(True, True, False, False, False, None)
        self.assertEqual(v.measure(), v.measure(True))
        self.assertEqual(v.measure(True), mission.Span(F(7, 10), 1))
        self.assertEqual(mission.budget(18, "4E") * F(7, 10), F(35, 12))
        self.assertEqual(mission.budget(19, "4E"), F(25, 8))
        state = {"hp": 21, "paid": [1, 3], "grid": "square"}
        trace = day.Trace(
            "4E", 18, ("a", "b", "c", "d"), "square", 100, 123, digest(state)
        )
        linked = ambush.connect(v, previous=trace, received=state)
        self.assertEqual((linked.at, linked.continuation), (123, True))
        self.assertRaises(
            ValueError, ambush.connect, v, previous=trace, received=dict(state, hp=27)
        )
        self.assertRaises(ValueError, ambush.connect, v, previous=None, received=None)

    def test_not_a_prevention_rate(self):
        ratios = ambush.scope()
        kept = [q for q in ratios if q["wave"] == "all" and q["state"] == "current"]
        self.assertEqual(len(kept), 24)
        self.assertEqual(
            [sum(t[k] for t in kept) for k in ("cases", "reached", "held")],
            [7680, 7559, 121],
        )
        self.assertTrue(
            all(
                v["earlyTested"] is False and v["rankEligible"] is False for v in ratios
            )
        )
