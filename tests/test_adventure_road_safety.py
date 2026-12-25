"""Same people, a break in danger, and missions with or without an escort endpoint."""

import json
import lzma
import unittest
from dataclasses import replace
from fractions import Fraction as F

from strength.adventure import rescue_window as window
from strength.adventure import road_safety as report
from strength.adventure.captive_report import data


class Timings(unittest.TestCase):
    def setUp(self):
        self.road = window.Checkpoint(
            "route", 6, report.prior.CURRENT.targets, 1, 2, 4, 0, 3
        )
        self.station = replace(
            self.road, tick=21, alive=0, stable=0, dead=7, cleared=7, arrived_safe=0
        )

    def test_new_danger_preserves_the_rescue(self):
        pair = window.Rescue(self.road, self.station)
        self.assertEqual(pair.accepted().labels(), "SSD")
        self.assertEqual(self.station.status().labels(), "DDD")
        self.assertEqual(
            report.prior.CURRENT.read(pair.result(closed=4), True), (F(11, 12),) * 2
        )
        self.assertEqual(
            report.prior.CURRENT.read(pair.result(), True), (F(11, 12), F(1))
        )
        self.assertEqual(
            report.prior.CURRENT.read(
                pair.escort(present=0, conditions_met=0, failed=7), True
            ),
            (F(3, 4),) * 2,
        )
        self.assertEqual(
            report.prior.CURRENT.read(pair.result(closed=4), False), (F(1, 6),) * 2
        )

    def test_a_pause_is_not_safety(self):
        for which in ("pursuit", "ongoing", "uncertain"):
            partial = replace(self.road, **{which: 1})
            self.assertEqual(partial.status().labels(), "?SD")
        self.assertEqual(replace(self.road, arrived_safe=0).status().labels(), "??D")
        self.assertEqual(replace(self.road, stable=0).status().labels(), "S?D")
        self.assertEqual(
            replace(self.road, cleared=3, arrived_safe=0).status().labels(), "SSD"
        )
        self.assertEqual(
            replace(self.road, cleared=3, ongoing=3).status().labels(), "??D"
        )

    def test_escort_needs_the_correct_person_and_the_promised_condition(self):
        r = window.Rescue(self.road, replace(self.road, tick=9))
        self.assertEqual(
            list(r.escort(present=1, conditions_met=3).values()), [True, None, None]
        )
        self.assertEqual(
            list(r.escort(present=3, conditions_met=1, failed=2).values()),
            [True, False, None],
        )
        self.assertEqual(
            list(window.Rescue(self.road).escort(present=0, conditions_met=0).values()),
            [None] * 3,
        )
        with self.assertRaises(ValueError):
            window.Rescue(self.road).escort(present=1, conditions_met=1)
        with self.assertRaises(ValueError):
            r.escort(present=1, conditions_met=1, failed=1)
        with self.assertRaises(ValueError):
            r.result(closed=1)

    def test_cross_route_or_wrong_subject(self):
        for k, x in (
            ("tick", 5),
            ("route", "other"),
            ("roster", tuple(reversed(self.road.roster))),
        ):
            with self.assertRaises(ValueError):
                window.Rescue(self.road, replace(self.station, **{k: x}))
        for k, x in (
            ("roster", ("A", "A", "B")),
            ("stable", 1),
            ("dead", 8),
            ("alive", True),
        ):
            with self.assertRaises(ValueError):
                replace(self.road, **{k: x})


class Road(unittest.TestCase):
    def test_full(self):
        self.assertEqual(report.verify(), (492, 123))
        self.assertFalse(
            json.loads((report.PUBLIC / "evidence.json").read_bytes())["rankEligible"]
        )
        rows = data(report.PUBLIC / "people.csv")
        for x in rows:
            self.assertEqual(int(x["unknown"]), int(x["stableInDanger"]))
            self.assertEqual(
                int(x["n"]) * 3, sum(int(x[k]) for k in ("first", "dead", "unknown"))
            )
            if x["index"] == "0":
                self.assertEqual(int(x["net"]), 0)
        for mode, values in (
            ("square", [23452, 20318, 5834, 43, 117, 30825, 140, 595]),
            ("alternating", [23452, 20814, 5894, 34, 85, 30327, 118, 596]),
        ):
            group = [
                x
                for x in rows
                if x["batch"] == "all" and x["grid"] == mode and x["arm"] == "respond"
            ]
            self.assertEqual(
                [
                    sum(int(x[k]) for x in group)
                    for k in (
                        "n",
                        "first",
                        "carried",
                        "securedAfter",
                        "heldTheRoad",
                        "unknown",
                        "stableSafe",
                        "stationDeath",
                    )
                ],
                values,
            )

    def test_payment_without_admission(self):
        with lzma.open(report.PUBLIC / report.TAPE) as f:
            _, rows = json.loads(next(f))
        r = next(x for x in rows if x[-1] and x[4][2])
        record, *trace = r[4:]
        report.admit("sample", record, trace, False)
        trace[2][0][1] = "off"
        with self.assertRaises(ValueError):
            report.admit("sample", record, trace, False)
        trace[2][0][1] = "home"
        trace[1][1][5] = record[2]
        with self.assertRaises(ValueError):
            report.admit("sample", record, trace, False)
