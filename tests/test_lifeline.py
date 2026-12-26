"""No trigger by omniscience, no free second slot, no passenger without consent."""

import csv
import gzip
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace as NS
from unittest import TestCase

from strength import lifeline_view as viewer
from strength.adventure import grid_policy as grid
from strength.adventure import lifeline_appeal as appeal
from strength.adventure import lifeline_choice as rule
from strength.adventure import lifeline_fresh as fresh
from strength.adventure import lifeline_grid as cells
from strength.adventure import lifeline_play as game
from strength.adventure import lifeline_report as results
from strength.adventure import lifeline_requests as requests
from strength.adventure import lifeline_trip as trip
from strength.adventure.field_challenges import Check

HIT = rule.Exposure("seen", False, 23, False, True)
MAIN = rule.Exit(1, "scroll", 23, 0, (HIT,))
SCENE = rule.Facts(4, 3, 1, 1, True, False, True, False, False, (MAIN,))


class Observe(TestCase):
    def test_personal_risk_before_last(self):
        self.assertEqual(rule.decide(SCENE, "measured"), "damage")
        self.assertEqual(rule.decide(SCENE, "fixed"), "wait")
        self.assertEqual(rule.decide(replace(SCENE, group_now=True), "measured"), "together")
        self.assertEqual(rule.decide(replace(SCENE, immediate=False), "measured"), "no-route")
        self.assertEqual(rule.decide(replace(SCENE, aid=True), "measured"), "care")

    def test_unknown_order(self):
        for first, want in [(True, "handoff"), (False, "damage"), (None, "damage")]:
            helper = replace(MAIN, actor=2, threats=(replace(HIT, before=first),))
            scene = replace(SCENE, exits=(MAIN, helper))
            self.assertEqual(rule.decide(scene, "measured"), want)
            if first is None:
                self.assertEqual(rule.decide(scene, "late"), "handoff")

    def test_only_real_support(self):
        self.assertEqual(rule.endangered(replace(MAIN, protection=1), "measured"), "open")
        self.assertEqual(
            rule.endangered(replace(MAIN, threats=(replace(HIT, loss=0, control=True),)), "measured"),
            "control",
        )
        self.assertEqual(
            rule.endangered(replace(MAIN, threats=(replace(HIT, loss=0, control=True),)), "impact"), "open"
        )
        with self.assertRaises(ValueError):
            rule.decide(replace(SCENE, exits=(MAIN, MAIN)), "measured")
        with self.assertRaises(ValueError):
            rule.endangered(replace(MAIN, payment="off-site"), "early")

    def test_remaining_reader_has_to_prepare(self):
        strong = replace(MAIN, hp=60)
        view = replace(SCENE, active=1, exits=(strong,), group_soon=True)
        self.assertEqual(rule.decide(view, "measured"), "assemble")
        self.assertEqual(rule.decide(replace(view, group_soon=False), "measured"), "last")

    def test_domain_data_prohibited(self):
        self.assertFalse(
            any(k in SCENE.__dict__ for k in ("seed", "initiative", "nextRoll", "score", "enemyHP"))
        )
        self.assertFalse(any(k in HIT.__dict__ for k in ("stock", "recharged", "saveDC", "roll")))

    def test_team_outlook_does_not_read_recharge(self):
        witness = NS(i=0)
        foe = NS(i="e")
        peer = NS(i="v")
        g = NS(
            book=Counter(),
            witnesses={0: NS(ranges={})},
            stops={(0, "e"): 10},
            sight=lambda a, b, r: True,
            loss={},
        )
        self.assertTrue(fresh.base(g, witness, witness, [foe], None)[0].control)
        self.assertFalse(fresh.in_area(g, witness, witness, [foe, peer], None)[0].control)
        self.assertTrue(fresh.in_area(g, witness, witness, [foe], None)[0].control)

    def test_scroll_is_shared_and_slots_are_not(self):
        ledger = Counter(cast=2, start=1, trip=1)
        note = {"payments": [[3, "spell", 1, 0, True], [0, "spell", 1, 0, False]]}
        game.reconcile(ledger, note)
        note["payments"][1][0] = 3
        with self.assertRaises(ValueError):
            game.reconcile(ledger, note)
        with self.assertRaises(ValueError):
            game.reconcile(
                Counter(scroll=1, laterScroll=1, start=1), {"payments": [[1, "scroll", 1, 1, True]]}
            )

    def test_missing_reaction_loses_hold(self):
        caster = NS(awake=True, focus=(trip.WATCH, 7, (), 8), react=False)
        g = NS(
            party=[caster],
            book=Counter(scroll=1),
            held_spell=(0, "scroll", 2),
            release=lambda h: setattr(h, "focus", None),
        )
        trip.check_focus(g)
        self.assertIsNone(g.held_spell)
        self.assertIsNone(caster.focus)
        self.assertEqual((g.book["reactionLost"], g.book["scroll"]), (1, 1))
        trip.check_focus(g)
        self.assertEqual(g.book["reactionLost"], 1)

    def test_diagonal_fallback(self):
        path = [(0, 64), (1, 65), (0, 66)]
        args = {"square": {0: (10, 0)}, "alternating": {0: (15, 0)}}

        def verify(mode, _, pair):
            cells.move(mode, path, 0, 15, *pair)

        self.assertEqual(grid.choose(args, verify)["primary"], "square")
        args["square"][0] = (15, 0)
        self.assertEqual(grid.choose(args, verify)["primary"], "alternating")
        args["alternating"][0] = (10, 0)
        with self.assertRaises(grid.RangeConflict):
            grid.choose(args, verify)

    def test_coverage_uses_visible_footprint(self):
        self.assertTrue(cells.range_ok("square", (-1, 64), (-4, 64), 2, 10))
        self.assertFalse(cells.range_ok("square", (-1, 64), (-4, 64), 1, 10))


class Ask(TestCase):
    def test_check_floor_and_training(self):
        self.assertTrue(appeal.willing(Check(14), "single", 1, 0))
        self.assertTrue(appeal.willing(Check(5, 10, False, True), "single", 1, 0))
        self.assertFalse(appeal.willing(Check(5), "single", 1, 0))
        self.assertTrue(appeal.willing(Check(-1), "advantage", 1, 16))
        with self.assertRaises(ValueError):
            appeal.willing(Check(5), "single", 1, 20)

    def test_authority_and_action(self):
        row = Counter(signal=2, present=1, trip=1, actor=1, patrol=7, cast=1)
        note = {"round": 3, "payments": [[0, "spell", 1, 0, False]]}
        event = [2, 0, 4, [4], [14, 1, False, True], 1, 0, 1, [50]]
        self.assertEqual(requests.validate("single", row, note, [event]), {4})
        with self.assertRaises(ValueError):
            requests.validate("single", row, note, [event, event])
        with self.assertRaises(ValueError):
            requests.validate("single", row, {"round": 2}, [event])
        row["present"] = 7
        with self.assertRaises(ValueError):
            requests.validate("single", row, note, [event])
        event[3] = [4, 5, 6]
        event[8] = [30, 40, 50]
        self.assertEqual(requests.validate("delegate", row, note, [event]), {4, 5, 6})
        with self.assertRaises(ValueError):
            requests.validate("common", row, note, [event])


class Public(TestCase):
    def test_project_proof(self):
        results.verify()
        a = results.public()
        self.assertEqual(a["full"]["subjects"], 547)
        self.assertEqual(a["full"]["strictRuns"], 6 * 4 * 548 * 2)
        for f, n, h in a["files"]:
            p = results.PUBLIC / f
            raw = gzip.decompress(p.read_bytes()) if f.endswith(".gz") else p.read_bytes()
            self.assertEqual(len(raw.splitlines()), n + 1, f)

    def test_view_and_metadata(self):
        data = viewer.model()
        self.assertEqual(viewer.render(), viewer.PAGE.read_bytes())
        self.assertEqual(len(data["groups"]), 549)
        self.assertEqual(len(data["talk"]), 352)
        self.assertEqual(len(data["movement"]), 8)
        for key, series in data["rows"].items():
            for values in series.values():
                z = dict(zip(data["columns"], values, strict=True))
                self.assertEqual(z["n"], 7436 if key == "13@" else 572)
                self.assertEqual(z["personal"] + z["others"], z["safe"])
                self.assertEqual(z["open"] + z["safe"] + z["dead"], 4 * z["n"])
                self.assertEqual(z["patrol"] + z["patrolOpen"] + z["patrolDead"], 3 * z["n"])
                self.assertLessEqual(z["released"], z["start"])
                self.assertLessEqual(z["joined"], z["station"])

    def test_outcome_intervals(self):
        with (results.PUBLIC / "delay.csv").open(encoding="utf-8-sig") as fp:
            for r in csv.DictReader(fp):
                self.assertEqual(sum(int(r[k]) for k in game.CHECKS), int(r["n"]))
                self.assertEqual(
                    int(r["laterAfterNoOperator"]) + int(r["neverAfterNoOperator"]), int(r["operator"])
                )
                self.assertEqual(int(r["timely"]) + int(r["regained"]), int(r["again"]))
                self.assertLessEqual(int(r["nextIntactHandoff"]), int(r["recovered"]))

    def test_reversal_summary(self):
        a = results.public()
        with gzip.open(results.PUBLIC / "opposite.csv.gz", "rt", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), a["reversed"])
        self.assertEqual(sum(int(r["both"]) for r in rows), a["both"])
        self.assertTrue(all((int(r["first"]) + int(r["second"])) * int(r["net"]) < 0 for r in rows))
