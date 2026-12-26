"""Whole-cohort checks, in-table identities and a preserved counterexample at an occupied shaft."""

import unittest
from collections import Counter
from fractions import Fraction as F
from types import SimpleNamespace as Member

from strength import carrier_preview as webpage
from strength.adventure import carrier_control as roster
from strength.adventure import carrier_grip as rule
from strength.adventure import carrier_outcomes as report
from strength.adventure import carrier_yield as handoff
from strength.adventure.captive_report import data


class Holdout(unittest.TestCase):
    def test_reservations(self):
        draws = roster.roster()
        self.assertEqual(len(draws), 572)
        self.assertEqual(len({d[0] for d in draws}), 572)
        for group in (draws[:286], draws[286:]):
            self.assertEqual(len({r[2] for r in group}), 286)
            self.assertEqual(
                set(Counter(n for r in group for n in r[2]).values()), {66}
            )
        self.assertFalse({c[0] for c in draws} & {c[0] for c in roster.T.pilot.draws()})

    def test_exchange(self):
        self.assertEqual(handoff.verify(), [120, 1770, 192, 1226])
        self.assertEqual(report.verify(), [672, 840, 1890, 1560])
        assignments = data(report.PUBLIC / "matched.csv")
        initial = [
            r
            for r in assignments
            if r["name"] != "Ref" and r["before"] == "base" and r["after"] == "give"
        ]
        self.assertEqual(len(initial), 156)
        for r in initial:
            self.assertEqual(int(r["finish"]), int(r["won"]) - int(r["lost"]))
            self.assertEqual(int(r["safe"]) + int(r["dead"]) + int(r["unknown"]), 0)
            self.assertEqual(int(r["me"]) + int(r["friends"]), int(r["safe"]))
            if r["batch"] == "all":
                self.assertTrue(
                    int(r["finish"]) > 0
                    and int(r["safe"]) > 0
                    and int(r["dead"]) < 0
                    and r["dominates"] == "1"
                )
        self.assertEqual(
            [
                (t["name"], t["grid"], t["task"], t["batch"])
                for t in initial
                if int(t["finish"]) < 0
            ],
            [("Fighter", "alternating", "same", "a")],
        )
        roster_ = data(report.PUBLIC / "totals.csv")
        self.assertTrue(all(r["rankEligible"] == "False" for r in roster_))
        for t in data(report.PUBLIC / "directions.csv"):
            self.assertEqual(
                F(t["change"]) - F(t["referenceChange"]), F(t["netChange"])
            )
        for t in roster_:
            vals = [
                r
                for r in roster_
                if all(r[k] == t[k] for k in ("name", "grid", "task", "batch"))
            ]
            self.assertEqual(len(vals), 4)
            self.assertEqual(
                t["front"] == "1",
                not any(
                    int(q["safe"]) >= int(t["safe"])
                    and int(q["finish"]) >= int(t["finish"])
                    and int(q["dead"]) <= int(t["dead"])
                    and any(q[k] != t[k] for k in ("safe", "finish", "dead"))
                    for q in vals
                ),
            )

    def test_companion_and_failure(self):
        h = Member(
            i=1,
            path=3,
            pos=[0, 5, 75],
            active=True,
            awake=True,
            h=Member(
                entry=Member(
                    seat=Member(actor={"Athletics": Member(floor=1, modifier=1)})
                )
            ),
            flying=False,
            floating=False,
            climbing=False,
            ran=False,
            main=False,
            bonus=True,
        )
        other = Member(
            i=2,
            active=True,
            awake=True,
            flying=False,
            h=Member(running=False, climbing=False),
            climbing=False,
            pos=[0, 5, 85],
        )
        g = Member(
            line=1,
            turn=3,
            tick=15,
            knot=True,
            party=[h, other],
            sight=lambda *args: False,
            rng=Member(source=Member(number=lambda k, n: 10)),
        )
        log = []
        rule.transfer(g, h, (None, 2), log)
        self.assertFalse(log)
        g.sight = lambda *args: True
        rule.transfer(g, h, (None, 3), log)
        self.assertFalse(log)
        rule.transfer(g, h, (None, 2), log)
        self.assertEqual((len(log), g.line, h.climbing), (1, 1, False))
        g.rng.source.number = lambda k, n: 11
        rule.transfer(g, h, (None, 2), log)
        self.assertEqual((len(log), g.line, h.climbing), (1, 1, False))
        rule.transfer(g, h, (None, 2), [])
        self.assertEqual((h.main, h.path, h.climbing, g.line), (False, 3, True, None))

    def test_display(self):
        self.assertEqual(webpage.render(), webpage.PAGE.read_bytes())
        rows = webpage.payload()["cases"]
        self.assertEqual(len(rows), 168)
        for a, b in [(rows["Wizard/square/same/all"], rows["Ref/square/same/all"])]:
            self.assertEqual(
                (a[3][0] - a[1][0], a[3][1] - a[1][1], a[3][2] - a[1][2]), (5, -14, 10)
            )
            self.assertEqual(a[3][0] - b[3][0], a[1][0] - b[1][0])


class Aftermath(unittest.TestCase):
    def test_following_the_actual_exit(self):
        from strength.adventure import carrier_costs as rescue

        self.assertEqual(rescue.verify(), [672, 840, 2010, 1560, 672, 239])
        raw = data(rescue.PUBLIC / "additional.csv")
        totals = [t for t in raw if t["batch"] == "all"]

        def count(name):
            return sum(int(t[name]) for t in totals)

        self.assertEqual(
            (
                count("checked"),
                count("touched"),
                count("complete"),
                count("moving"),
                count("upper"),
            ),
            (25483, 12027, 215, 0, 11812),
        )
        self.assertEqual(
            (
                count("blocked"),
                count("fellDead"),
                count("fall"),
                count("falls5"),
                count("additionalDeath"),
            ),
            (24, 78, 988, 12, 28),
        )
        self.assertEqual(count("assisted") + count("walked"), count("complete"))
        self.assertEqual(count("descent"), 2)
        for t in data(rescue.PUBLIC / "pending.csv"):
            if t["status"] == "occupied":
                self.assertEqual((t["prior"], t["now"], t["added"]), ("1", "1", "0"))
            if t["status"] == "descent":
                self.assertEqual(
                    (t["seed"], t["name"], t["grid"], t["task"]),
                    ("3621910280", "Druid", "square", "fast"),
                )
        trial = [
            t
            for t in data(rescue.PUBLIC / "matched.csv")
            if t["name"] != "Ref"
            and t["batch"] == "all"
            and t["before"] == "base"
            and t["after"] == "give"
        ]
        self.assertEqual(
            (len(trial), sum(int(t["finish"]) > 0 for t in trial)), (52, 51)
        )
        self.assertTrue(
            all(
                int(t["safe"]) > 0 and int(t["dead"]) < 0 and t["dominates"] == "1"
                for t in trial
            )
        )
        page = webpage.payload()
        for k, v in page["cases"].items():
            for old, new in zip(v, page["extended"][k], strict=True):
                self.assertGreaterEqual(new[0], old[0])
                self.assertEqual(new[6:8], old[6:8])

    def test_witnessed_retarget(self):
        import json

        from strength.adventure import carrier_witness as proof

        self.assertEqual(proof.check(), 4)
        baseline, shared, *_ = json.loads(proof.PUBLIC.read_bytes())["routes"]
        for t, loss in ((baseline, 15), (shared, 47)):
            hits = [v for v in t["events"] if v[0:2] == [2, "hit"] and v[3] == 3]
            self.assertEqual(sum(v[4] - v[5] for v in hits), loss)
        self.assertEqual(baseline["events"][0], shared["events"][0])
