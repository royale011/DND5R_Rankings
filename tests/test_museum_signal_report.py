"""A cry, an order and an actual sighting confer different information."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction

from strength.adventure import grid_policy
from strength.adventure import museum_counts as counts
from strength.adventure import museum_custody as audit
from strength.adventure import museum_evidence as e
from strength.adventure import museum_floor as floor
from strength.adventure import museum_path as path
from strength.adventure import museum_signal_report as report
from strength.adventure import museum_sill as sill
from strength.adventure import museum_threshold as gate
from strength.adventure.captive_report import data


class Signal(unittest.TestCase):
    def setUp(self):
        self.arrival = e.Observation(30, "green", True, doorway_seen=True)
        self.call = e.Witness(24, e.JUNCTION, True, "green", True)

    def status(self, src, listener=None, channel="clear", known=True):
        return e.decision(listener or self.arrival, src, channel, exit_known=known)

    def test_reasons_are_personal(self):
        for other in (
            e.Witness(24, e.GLASS),
            replace(self.call, at=31),
            replace(self.call, detail="grey"),
            replace(self.call, understood=False),
            replace(self.call, capable=False),
            replace(self.call, own_turn=False),
        ):
            self.assertFalse(self.status([other])["early"])
        self.assertFalse(self.status([self.call], channel="muffled")["early"])
        self.assertEqual(
            self.status([self.call], replace(self.arrival, visible=False))["response"],
            "watch",
        )
        self.assertTrue(self.status([self.call], known=False)["early"])
        self.assertFalse(self.status([self.call], known=False)["ready"])
        self.assertTrue(self.status([self.call])["ready"])
        self.assertTrue(self.status([self.call, self.call])["early"])
        self.assertFalse(self.status([replace(self.call, at=25)])["ready"])
        self.assertEqual(self.status([self.call], channel="blocked")["facts"], ())
        self.assertEqual(e.audible(60, 50), 1)
        self.assertEqual(e.audible(60, 10), Fraction(26, 36))

    def test_handoff_does_not_pass_the_coat(self):
        runner = replace(self.arrival, marker="blue")
        self.assertFalse(self.status([self.call], runner)["early"])
        self.assertEqual(
            self.status([self.call], runner)["staged"],
            self.status([self.call])["staged"],
        )
        guard = replace(self.call, screened_exit=True)
        self.assertTrue(self.status([guard], runner)["early"])
        self.assertFalse(
            self.status([guard], replace(runner, doorway_seen=False))["early"]
        )

    def test_direct_chase(self):
        def pair(upper=True, lower=True, post=e.WEST):
            return (
                (24, "green", "sentinel", e.NORTH, e.SOUTH, post, upper, lower),
                (30, "green", "sentinel", e.LIP, e.NORTH, post, upper, lower),
            )

        self.assertTrue(
            self.status([], replace(self.arrival, trail=pair()), channel="blocked")[
                "early"
            ]
        )
        a, b = pair()
        for steps in (
            (a,),
            (b, b),
            (a, b[:2] + ("other",) + b[3:]),
            pair(upper=False),
            pair(post=path.EAST),
        ):
            self.assertFalse(
                self.status([], replace(self.arrival, trail=steps))["early"]
            )
        self.assertFalse(e.aperture(e.WEST, e.JUNCTION, True, False))
        self.assertTrue(e.aperture(e.WEST, e.JUNCTION, True, True))
        hit = (30, "green", "V9", e.SOUTH, e.NORTH, e.WEST, True, True, "pursuit-grab")
        self.assertTrue(self.status([], replace(self.arrival, contact=hit))["early"])
        self.assertFalse(
            self.status([], replace(self.arrival, contact=hit[:-1] + ("patrolling",)))[
                "early"
            ]
        )

    def test_grid(self):
        self.assertEqual(path.debit(False, False), (25, 5))
        self.assertEqual(path.debit(True, False), (30, 5))
        self.assertEqual(path.debit(True, True), (25, 5))
        self.assertEqual(
            [path.shortest((2, 8), alt, True)[0] for alt in (False, True)], [40, 40]
        )
        with self.assertRaises(grid_policy.RangeConflict):
            path.check((*path.SOUTH, path.SILL), True, 30)
        with self.assertRaises(ValueError):
            path.check(((5, 4), (6, 4)), False, 30)

    def test_posts(self):
        a = [i for i in e.layouts() if not i["edge"]]
        self.assertEqual(len(a), 66)
        self.assertEqual(
            [
                sum(bool(i[k]) for i in a)
                for k in ("junction", "opener", "caseAndOpener")
            ],
            [65, 60, 51],
        )
        self.assertFalse(e.from_10((4, 9), e.GLASS))
        self.assertTrue(e.from_10((4, 9), e.GLASS, True))


class Physical(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables = report.verify()
        cls.raw = [
            json.loads(x["payload"]) for x in data(report.PUBLIC / "native.csv.gz")
        ]
        cls.cards = json.loads((report.PUBLIC / "evidence.json").read_bytes())["cards"]
        cls.entries = {
            counts.ident(x["q"]): x
            for x in cls.raw
            if x["q"]["visit"] == "pair" and "warrant" not in x["q"]
        }

    def test_historical_witness(self):
        old = [e.history(v) for v in self.raw if v["q"]["visit"] == "witness"]
        self.assertEqual(len(old), 64)
        self.assertEqual(sum(t["visiblePursuit"] for t in old), 0)
        self.assertEqual(sum(t["firstPossibleCall"] == t["left"] for t in old), 32)

    def test_no_bonus_guard_turn(self):
        v = next(iter(self.entries.values()))
        p = floor.party(v, self.cards)
        c = dict(stop="", actor=p.roster[p.carrier], at=7524)
        obs = e.Observation(c["at"], "green", True)
        now = e.decision(
            obs, [e.Witness(c["at"], e.GLASS, True, "green", True)], "clear"
        )
        none = e.decision(obs, [], "blocked")
        a = gate.cross(p, 0, c, now)
        self.assertTrue(a["early"])
        self.assertFalse(a["ready"])
        self.assertEqual(a["events"], gate.cross(p, 0, c, none)["events"])
        earlier = gate.cross(p, 0, c, now, rush=False)
        self.assertTrue(
            any(t == 7524 and k == "grapple" for t, k, *rest in earlier["events"])
        )

    def test_receipt(self):
        v = next(x for x in self.raw if x["receipt"])
        base = self.entries[counts.ident(v["q"])]
        for change in (
            lambda x: x["hand"].pop(2),
            lambda x: x["box"].update(holder="guard"),
            lambda x: x["q"]["warrant"].update(paid="invented"),
            lambda x: x.update(final=True),
            lambda x: x["hand"][-1].__setitem__(0, 7560),
        ):
            y = deepcopy(v)
            change(y)
            with self.assertRaises(ValueError):
                audit.custody(y, base, self.cards)
        self.assertEqual(
            {x["q"]["omit"] for x in self.raw if "omit" in x["q"] and not x["receipt"]},
            {"no-window", "no-identity", "no-runner", "leave-on-ground"},
        )

    def test_pull(self):
        sample = next(x for x in self.raw if x["receipt"] and x["q"]["warrant"]["hold"])
        p = floor.party(self.entries[counts.ident(sample["q"])], self.cards)
        repeat = sample["q"]["warrant"]["repeat"]
        self.assertEqual(
            sill.direct(p, repeat, policy="hold")["stop"], "at-open-window"
        )
        pulled = sill.direct(p, repeat, policy="pull")
        self.assertEqual(pulled["stop"], "pulled-from-sill")
        self.assertTrue(
            any(t[1] == "pull" and t[-2] + t[-1] <= 30 for t in pulled["events"])
        )

    def test_intervention_and_exit(self):
        d = {
            (r["scene"], r["rule"]): r
            for r in data(report.PUBLIC / "comparisons.csv")
            if r["mode"] == "square" and r["part"] == "all"
        }
        for scene in ("original", "original-pause"):
            base = d[scene, "muffled"]
            sight = d[scene, "chase"]
            self.assertEqual(
                (base["entered"], base["door"]), (sight["entered"], sight["door"])
            )
            self.assertEqual(base["got"] == sight["got"], scene == "original")
        self.assertEqual(d["reassigned", "words"]["match"], "0")
        self.assertGreater(int(d["reassigned", "cordon"]["match"]), 0)
        self.assertTrue(all(not v["final"] for v in self.raw))


if __name__ == "__main__":
    unittest.main()
