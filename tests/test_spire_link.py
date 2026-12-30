"""Paid journeys, the activation rule, and two independently earned half shares."""

import unittest
from dataclasses import replace
from fractions import Fraction as F
from itertools import product

from strength.adventure import spire_link as trip
from strength.adventure.spire_delivery import ALL, Event, crossing, evaluate
from strength.score_ranges import Span

NO = trip.Stock(False, ())
PACT = trip.Stock(True, (), 3, 3)
SOLO = (PACT, NO, NO, NO)
ME = frozenset([0])
HALF = F(1, 2)


class Journey(unittest.TestCase):
    def test_pinned_data(self):
        trip.run()
        self.assertEqual(len(list(trip.clocks())), 210)

    def test_lift(self):
        self.assertIsNone(trip.lift(fallen=False, at=456))
        for start, finish in [
            (0, 180),
            (59, 180),
            (60, 180),
            (119, 180),
            (120, 420),
            (180, 420),
            (300, 420),
            (360, 660),
        ]:
            self.assertEqual(trip.lift(fallen=True, at=start), finish)
        self.assertRaises(ValueError, trip.lift, fallen=True, at=-1)

    def test_slot_counts(self):
        # One sole carrier must take three passengers, returning twice.
        # A second caster removes both returns. A shared destination needs only a scout.
        for counts in product(range(6), repeat=4):
            team = tuple(trip.Stock(True, (4,) * c) for c in counts)
            for mode, n in [("off", 5), ("individual", 3), ("shared", 1)]:
                expected = (
                    min(n, 2)
                    if sum(bool(c) for c in counts) >= 2
                    else n
                    if max(counts) >= n
                    else 0
                )
                s = trip.Site(mode, 120)
                log = trip.best(team, s)
                self.assertEqual(log.door_casts if log else 0, expected)
                if log:
                    self.assertEqual(log.at_upper, ALL)
                    self.assertEqual(
                        sum(c.calls() for c in log.remaining), sum(counts) - expected
                    )
                    self.assertEqual(
                        evaluate(crossing(team, s, log)).ascent, log.seconds
                    )

    def test_activation_is_personal(self):
        s = trip.Site("individual", 120)
        self.assertIsNone(trip.trace(SOLO, s, trip.route("share", 0, (0,))))
        self.assertIsNone(trip.trace(SOLO, s, trip.route("return", 0, (0,))[1:]))
        log = trip.best(SOLO, s)
        self.assertEqual(
            (log.seconds, log.door_casts, log.activated), (36, 3, (ME, frozenset()))
        )
        both = trip.best(SOLO, replace(s, link="shared"))
        self.assertEqual((both.seconds, both.door_casts), (24, 1))
        self.assertRaises(ValueError, trip.trace, SOLO, s, (("ride", 0, 1),))
        self.assertRaises(ValueError, trip.trace, SOLO, s, (("out", 0, 0),))
        self.assertIsNone(
            trip.trace(SOLO, s, (("out", 0, 1), ("back", 0, None), ("out", 0, 1)))
        )

    def test_one_minute_is_not_free(self):
        s = trip.Site("off", 90, ME)
        self.assertIsNone(trip.best(SOLO, replace(s, seconds=89)))
        self.assertIsNone(trip.best(SOLO, replace(s, ready=frozenset())))
        log = trip.best(SOLO, s)
        self.assertEqual(
            (log.door_casts, log.seconds, log.rite_used, log.remaining[0].pact),
            (5, 90, ME, 0),
        )
        steps = tuple((op, i, j) for _, op, i, j in log.actions)
        self.assertIsNone(
            trip.trace(SOLO, replace(s, seconds=300), steps + (("rite", 0, None),))
        )
        spent = trip.spent_once(SOLO)
        self.assertIsNone(trip.best(spent, replace(s, seconds=200)))
        self.assertIsNone(trip.best(spent, trip.Site("individual", 95, ME)))
        self.assertEqual(trip.best(spent, trip.Site("individual", 96, ME)).seconds, 96)
        self.assertEqual(replace(PACT, pact=0).restore().pact, 2)

    def test_report(self):
        team = (replace(NO, eye=True, sight=True, slots=(3, 4)), *SOLO[:3])

        def reports(**kw):
            p = {"mode": "eye", "focus": True, "logs": True, "visible": True}
            p.update(kw)
            return list(trip.briefing(team, **p))

        i, left, sec, cost, who = reports()[0]
        self.assertEqual((i, left[0].slots, sec, cost, who), (0, (3,), 90, 4, ALL))
        for defect in ({"visible": False}, {"passable": False}, {"walk_ft": 18001}):
            b = reports(**defect)[0]
            self.assertFalse(b[-1])
            self.assertEqual(b[1][0].slots, (3,))
        self.assertEqual(reports(logs=False)[0][-1], ME)
        self.assertEqual(reports(mode="sensor")[0][2:], (600, 3, ME))
        self.assertFalse(reports(mode="sensor", focus=False))
        self.assertFalse(reports(mode="sensor", range_ft=5281, walk_ft=5400))
        self.assertIsNone(trip.best(left, trip.Site("individual", 120, directions=ME)))
        self.assertTrue(trip.best(left, trip.Site("individual", 120, directions=who)))

    def test_boundaries(self):
        s = trip.Site("individual", 120)
        for kw in ({"distance": 501}, {"safe": False}, {"directions": frozenset()}):
            self.assertIsNone(trip.best(SOLO, replace(s, **kw)))
        rows = trip.ranges()
        self.assertEqual([r["distance"] for r in rows if r["offset"]], [475, 525])
        self.assertTrue(all(r["all"] == (r["distance"] <= 500) for r in rows))
        self.assertEqual({r["grid"] for r in rows if r["primary"]}, {"square"})


class Dock(unittest.TestCase):
    def test_independent_results(self):
        for cleared, landed, a, b in product((True, False), repeat=4):
            entries = ([Event(1, "clear")] if cleared else []) + (
                [Event(2, "flight", ALL)] if landed else []
            )
            x = evaluate(entries, dock_closed=a, ascent_closed=b)
            self.assertEqual(
                x.score,
                Span(
                    HALF * (cleared + landed),
                    HALF * ((cleared or not a) + (landed or not b)),
                ),
            )
        x = evaluate([Event(2, "clear"), Event(4, "board", ALL)])
        self.assertEqual(x.boarded, ALL)
        self.assertEqual(x.score, Span(HALF, 1))
        self.assertRaises(ValueError, evaluate, [Event(5, "ship", ALL)])
        self.assertRaises(
            ValueError,
            evaluate,
            [Event(2, "clear"), Event(3, "blocked"), Event(4, "board", ALL)],
        )
        self.assertRaises(
            ValueError, evaluate, [Event(3, "clear"), Event(2, "board", ALL)]
        )

    def test_relay(self):
        s = trip.Site("individual", 120)
        log = trip.best(SOLO, s)
        legs = crossing(SOLO, s, log, start=20)
        self.assertEqual(evaluate(legs, dock_closed=True).score, Span.point(HALF))
        r = evaluate((Event(0, "clear"),) + legs)
        self.assertEqual(
            (r.dock, r.ascent, r.boarded, r.score), (0, 56, frozenset(), Span.point(1))
        )
        self.assertRaises(ValueError, crossing, trip.spent_once(SOLO), s, log)
        self.assertRaises(ValueError, crossing, SOLO, s, replace(log, ranks=0))
        self.assertRaises(ValueError, crossing, SOLO, replace(s, distance=501), log)
        self.assertIsNone(evaluate(legs[:-1]).ascent)

    def test_people_cannot_be_merged_across_times(self):
        early = [
            Event(1, "teleport", ALL - ME),
            Event(2, "return", ALL - ME),
            Event(3, "flight", ME),
        ]
        self.assertIsNone(evaluate(early).ascent)
        self.assertRaises(ValueError, evaluate, early + [Event(4, "flight", ME)])
        self.assertEqual(
            evaluate(
                early + [Event(7, "flight", ALL - ME), Event(9, "return", ALL)]
            ).ascent,
            7,
        )

    def test_mix_incapacitation_and_death(self):
        seen = [
            Event(0, "clear"),
            Event(1, "board", ALL - ME),
            Event(3, "flight", ME),
            Event(4, "down", ME),
        ]
        finish = Event(6, "ship", ALL - ME)
        self.assertEqual(evaluate(seen + [finish]).ascent, 6)
        killed = seen + [Event(5, "dead", ME), finish]
        self.assertIsNone(evaluate(killed).ascent)
        self.assertEqual(evaluate(killed + [Event(8, "revived", ME)]).ascent, 8)
        self.assertEqual(evaluate(killed, ascent_closed=True).score, Span.point(HALF))
        lost = [Event(0, "clear"), Event(1, "board", ALL), Event(3, "down", ME)]
        self.assertRaises(ValueError, evaluate, lost + [Event(6, "ship", ALL)])
        self.assertEqual(evaluate(lost + [Event(6, "ship", ALL, ME)]).down, ME)
        self.assertRaises(ValueError, Event, 1, "pad", ME, ME)
        self.assertRaises(ValueError, evaluate, [Event(8, "door", ALL)])
        self.assertRaises(ValueError, Event, 1, "flight", frozenset([4]))
