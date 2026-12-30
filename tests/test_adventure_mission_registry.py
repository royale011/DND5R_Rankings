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
                "summary.csv": 16,
                "verification.csv": 262,
                "decisions.csv": 18,
                "earlier.csv": 216,
                "limits.csv": 20,
            },
        )
        self.assertEqual(
            Counter(t.kind for t in self.entries.values()),
            Counter(registered=28, pilot=25),
        )
        self.assertEqual(sum(t.units for t in self.entries.values()), 1134)

    def test_linked_goals(self):
        for key, level, prior, later in (
            ("pangil", 10, "cleared", "saved"),
            ("hollow", 4, "ends", "defeated"),
        ):
            t = mission.current(level, key)
            flags = dict.fromkeys(dict(t.parts), None)
            flags[later] = True
            self.assertRaises(ValueError, t.value, flags)
            flags[prior] = False
            flags[later] = None
            self.assertRaises(ValueError, t.value, flags)
            flags[prior] = True
            self.assertEqual(t.value(flags).low, dict(t.parts)[prior])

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
        self.assertIsNone(win.measure(False))
        self.assertEqual(win.measure(), mission.Span.point(F(7, 10)))
        self.assertEqual(
            ambush.Sanctuary(False, None, False, True, False, True).measure(),
            mission.Span(F(3, 10), 1),
        )
        self.assertEqual(
            ambush.Sanctuary(False, None, True, True, False, True).measure(),
            mission.Span(F(3, 10), 1),
        )
        self.assertEqual(
            ambush.Sanctuary(False, None, True, False, True, True).measure(),
            mission.Span(F(3, 10), 1),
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

    def test_only_a_verified_bypass_can_use_common_starts(self):
        win = ambush.Passage(
            ambush.Sanctuary(False, None, True, True, True, False), True
        )
        wait = ambush.Passage(
            ambush.Sanctuary(False, None, False, True, False, False), False
        )
        self.assertEqual(wait.state.measure(), mission.Span(0, F(7, 10)))
        crew = ("pc", "b", "c", "d")
        transit = {"hp": 73, "paid": [2, 3]}
        trace = day.Trace("4E", 18, crew, "square", 111, 325, digest(transit))
        late = ambush.Passage(
            ambush.Sanctuary(True, True, False, False, False, True),
            False,
            trace,
            transit,
        )

        def departure(actor, **patch):
            roster = [actor, *crew[1:]]
            values = {
                "level": 19,
                "origin": "Carapace-Ridge",
                "condition": "same defenses",
                "seal": "breached",
                "ritualKnown": False,
                "roster": roster,
                "second": 0,
                "grid": "square",
                "seed": 123,
                "paid": {i: digest([i, "remaining"]) for i in roster},
            }
            values.update(patch)
            return ambush.RidgeStart(
                day.Trace(
                    "4E", 19, tuple(roster), "square", values["seed"], 0, digest(values)
                ),
                values,
                values["condition"],
            )

        a = departure("pc")
        b = departure("replacement")
        self.assertEqual(ambush.paired(late, wait, seat=0).route, "pending")
        result = ambush.paired(late, win, seat=0, common=(a, b))
        self.assertEqual(result.route, "separate")
        self.assertIsNone(result.campaign[1])
        self.assertEqual(result.campaign[0].at, 325)
        self.assertTrue(all(not o.continuation and o.at == 0 for o in result.openings))
        self.assertEqual(ambush.paired(late, late, seat=0).route, "carry")
        self.assertRaises(ValueError, ambush.paired, late, win, seat=0)
        self.assertRaises(ValueError, ambush.paired, late, late, seat=0, common=(a, b))
        self.assertRaises(ValueError, ambush.paired, wait, win, seat=0, common=(a,))
        for diff in (
            {"seed": 124},
            {"ritualKnown": True},
            {"condition": "other"},
            {"seal": "closed"},
            {"paid": {}},
        ):
            self.assertRaises(
                ValueError,
                ambush.paired,
                late,
                win,
                seat=0,
                common=(a, departure("replacement", **diff)),
            )
        b.balance["second"] = 99
        self.assertRaises(ValueError, ambush.paired, late, win, seat=0, common=(a, b))
        self.assertRaises(ValueError, ambush.Passage(wait.state, True).evidence)
