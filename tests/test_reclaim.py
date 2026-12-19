"""Handoff, body recovery, resurrection and reruns with the same original seats."""

import csv
import gzip
from unittest import TestCase
from unittest.mock import patch

from test_roles import INFO, card

from strength.adventure import reclaim_duty as duty
from strength.adventure import reclaim_life as life
from strength.adventure import reclaim_move as move
from strength.adventure import reclaim_packs as packs
from strength.adventure import reclaim_pause as pause
from strength.adventure import reclaim_report as report
from strength.adventure import reclaim_retry as retry
from strength.adventure import reclaim_scene as scene
from strength.adventure import reclaim_split as split
from strength.adventure.choice_battle import SITES
from strength.adventure.choice_climb import loadout
from strength.adventure.grid_policy import RangeConflict
from strength.adventure.relay_profile import key
from strength.adventure.relay_rescue import Moment

DATA = report.ROOT / "docs/work-notes/recovery-20261219"


def read(label):
    path = DATA / (label + ".csv")
    with (
        path.open(encoding="utf-8-sig")
        if path.exists()
        else gzip.open(str(path) + ".gz", "rt", encoding="utf-8-sig")
    ) as f:
        return list(csv.DictReader(f))


class Field(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, cls.selection = move.boards()

    def setUp(self):
        names = ("Cleric", "Fighter", "Wizard", "Rogue")
        self.cards = tuple(
            card(
                name,
                spells=(life.QUICK,) if i == 0 else (),
                slots=(1, 1, 1, 1, 1, 1, 1) if i in (0, 2) else (),
            )
            for i, name in enumerate(names)
        )
        g = split.Split(
            self.cards, {key(c): INFO for c in self.cards}, "square", 11, self.maps["square"], 0, "ordinary"
        )
        g.tick = 40
        g.previous = Moment(40, 2)
        g.traps_over = True
        g.order = (1, 2, 3, 0)
        g.deaths = {1: Moment(31, 0)}
        g.regrouped = False
        g.steps.update(mouth=1, line=1)
        for p, pt in zip(g.party, SITES["mouth"][1], strict=True):
            p.pos = pt
        g.party[0].pos = (2, 42)
        g.party[3].pos = (0, 42)
        g.party[1].life.kill("injury")
        self.g, self.p, self.q = g, *g.party[:2]

    def test_old_clock_is_not_a_new_turn(self):
        g = self.g
        turns = life.opportunities(g.order, g.previous, g.tick)
        self.assertEqual((next(turns), next(turns)), ((Moment(40, 3), 0), (Moment(41, 0), 1)))
        self.assertTrue(Moment(30, 4).timely(Moment(40, 3)))
        self.assertFalse(Moment(30, 3).timely(Moment(40, 3)))

    def test_slot_and_actual_component(self):
        g = self.g
        a = life.Aid(g, life.Kit(300, divine=False))
        a.run(g)
        self.assertEqual((self.q.hp, self.p.used, a.owner), (1, [(life.QUICK, 3)], None))
        self.assertTrue(self.q.life.prone)
        self.assertEqual(a.actions[0][:4], (40, 3, 0, 1))

    def test_late_without_diamond_no_ordinary_return(self):
        g = self.g
        g.deaths[1] = Moment(30, 0)
        life.Aid(g, life.Kit(300, divine=False)).run(g)
        self.assertTrue(self.q.life.dead)
        self.assertFalse(self.p.used)

    def test_one_action_divine_revival_and_persistent_penalty(self):
        g = self.g
        g.deaths[1] = Moment(30, 0)
        old = self.q.saves
        prior = self.q.h.entry.seat.actor["Athletics"].modifier
        a = life.Aid(g, life.Kit())
        a.run(g)
        self.assertEqual(a.actions[0][4:6], (life.LONG, 0))
        self.assertFalse(self.p.used or a.divine)
        self.assertEqual(self.q.saves, tuple(v - 4 for v in old))
        self.assertEqual(self.q.h.entry.seat.actor["Athletics"].modifier, prior - 4)
        self.assertEqual(self.q.h, self.q.aid.hand)
        self.q.life.harm(1)
        self.q.life.death_save(11)
        self.assertEqual(self.q.life.failed, 1)
        self.q.life.death_save(20)
        self.assertEqual(self.q.hp, 1)

    def test_hour_is_paid_and_never_a_simultaneous_rest(self):
        g = self.g
        g.deaths[1] = Moment(28, 0)
        aid = life.Aid(g, life.Kit(500, divine=False))
        aid.run(g)
        self.assertGreaterEqual(g.tick, 640)
        self.assertEqual((self.p.used, self.q.hp), ([(life.LONG, 5)], 1))
        start = g.tick
        record = pause.pause(g, "hour", aid)
        self.assertEqual(g.tick - start, 600)
        self.assertGreater(record["dice"], 0)
        self.assertEqual(record["resters"], 15)
        self.assertEqual(self.p.slots[4], 0)
        with self.assertRaises(ValueError):
            pause.pause(g, "hour", aid)

    def test_one_use_not_four(self):
        g = self.g
        g.party[2].life.kill("injury")
        g.deaths[2] = Moment(39, 0)
        aid = life.Aid(g, life.Kit())
        aid.run(g)
        self.assertEqual((scene.dead(g), len(aid.actions)), (4, 1))
        self.assertEqual(pause.pause(g, "prayer", aid)["prayer"], 0)

    def test_refused_does_not_restore(self):
        life.Aid(self.g, life.Kit(500, accept=False)).run(self.g)
        self.assertTrue(self.q.life.dead)

    def test_approach_does_not_ignore_distance_or_time(self):
        g = self.g
        self.p.pos = (0, 46)
        self.p.speed = 5
        g.deaths[1] = Moment(30, 4)
        a = life.Aid(g, life.Kit(300, divine=False))
        a.run(g)
        self.assertTrue(self.q.life.dead)
        self.assertFalse(self.p.used)
        self.assertEqual(a.walked, 1)

    def test_active_traps_get_no_free_hour(self):
        g = self.g
        g.traps_over = False
        a = life.Aid(g, life.Kit())
        a.run(g)
        self.assertEqual(pause.pause(g, "hour", a), {})
        self.assertTrue(self.q.life.dead)
        self.assertEqual(move.secure(g, move.Policy()), [])

    def test_book_recovery_never_creates_high_slots(self):
        w = self.g.party[2]
        w.slots = [0] * 7
        w.used = [("spent", r) for r in range(1, 8)]
        self.assertLessEqual(pause.arcane(w), 7)
        self.assertEqual(w.slots[-2:], [0, 0])
        w.check()
        with self.assertRaises(ValueError):
            pause.arcane(w)

    def test_gear_control_and_secure_does_not_award_a_life(self):
        g = self.g
        self.assertEqual(move.secure(g, move.Policy(line=False)), [])
        t = g.tick
        rows = move.secure(g, move.Policy())
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(r[0], 1)
        self.assertGreaterEqual(r[2], r[3])
        self.assertLessEqual(max(r[6]), r[7] * 2)
        self.assertEqual(g.tick, t + r[2])
        self.assertEqual((g.steps["acquired"], scene.dead(g), scene.passed(g)), (0, 2, 0))
        g.picked = True
        with self.assertRaises(ValueError):
            move.secure(g, move.Policy())

    def test_only_survivor_and_strict_pair(self):
        g = self.g
        for p in g.party[2:]:
            p.life.kill("injury")
        self.assertFalse(move.secure(g, move.Policy(hands=2)))
        rows = move.secure(g, move.Policy())
        self.assertEqual(sorted(r[0] for r in rows), [1, 2, 3])
        self.assertEqual(len({r[-1] for r in rows}), 3)
        self.assertTrue(all(r[1] == 0 for r in rows))

    def test_not_teleported_with_the_cache(self):
        g = self.g
        rows = move.secure(g, move.Policy())
        g.steps["delivered"] = 1
        g.teleported = True
        self.assertEqual(move.carry_home(g, rows, move.Policy()), [])

    def test_stable_is_not_dead_or_rested(self):
        q = self.g.party[3]
        q.life.harm(q.hp)
        q.life.stabilize()
        scene.settle(self.g)
        self.assertEqual(q.hp, 1)
        self.assertTrue(self.q.life.dead)

    def test_loaded_line_and_unavailable_seat(self):
        g = self.g
        g.absent = frozenset({1})
        self.q.active = False
        g.bags = loadout(("Cleric", "Fighter", "Wizard", "Rogue"))
        g.steps["line"] = 0
        self.assertFalse(g.station(frozenset({3})))
        g.steps["line"] = 1
        self.assertTrue(g.station(frozenset({3})))
        self.assertNotIn(3, g.bags[:3])
        self.assertFalse(g.party[3].active)
        self.assertEqual(g.out, {3})
        with self.assertRaises(ValueError):
            g.save(g.party[3], 1, 15, "unrelated")

    def test_rear_assignment_requires_sufficient_crew(self):
        g = self.g
        self.assertFalse(g.station(frozenset((0, 2, 3))))
        self.assertEqual(g.out, set())

    def test_previously_dead_is_not_a_strategy_input(self):
        g = self.g
        ready = [p for p in g.party if p.awake]
        back = duty.dispatch_team(ready, "duo")
        for p in ready:
            p.dead_at = 30
        self.assertEqual(duty.dispatch_team(ready, "duo"), back)
        self.assertEqual(len(back), 1)
        ready[0].life.hp = 1
        self.assertEqual(duty.dispatch_team(ready, "injuries"), frozenset((0,)))

    def test_do_not_use_the_next_save_to_decide_what_to_try(self):
        group = [p for p in self.g.party if p.awake]
        self.p.life.hp = 1
        self.assertNotIn(self.p, retry.willing(group))
        self.assertIn(group[1], retry.willing(group))

    def test_controls_never_vote(self):
        self.assertEqual(self.selection, {"primary": "square", "quarantined": {}})
        with self.assertRaises(RangeConflict):
            move.audit("square", "chute", ([(0, 0, 70)] * 14 + [(0, 0, 0)] * 7 + list(move.CACHE), [10] * 23))
        bad = move.audit

        def mismatch(m, k, row):
            if m == "square":
                raise RangeConflict("range")
            bad(m, k, row)

        with patch.object(move, "audit", mismatch):
            available, decision = move.boards()
            self.assertEqual(list(available), ["alternating"])
            self.assertEqual(decision["primary"], "alternating")
        with patch.object(move, "audit", side_effect=RangeConflict("both")), self.assertRaises(RangeConflict):
            move.boards()

    def test_repacking_needs_actual_capacity(self):
        self.assertIsNone(packs.distribute((50, 50), (60,)))
        self.assertIsNotNone(packs.distribute((50, 70), (60, 40)))
        with self.assertRaises(ValueError):
            packs.certificate(("Bard",) * 4, 3, 1, False)


class Evidence(TestCase):
    @classmethod
    def setUpClass(cls):
        import json

        cls.index = json.loads((DATA / "audit.json").read_bytes())

    def test_frozen_sources_and_implementations(self):
        from strength.adventure.live_pilot import sha

        self.assertFalse(self.index["formal"] or self.index["weightChange"])
        self.assertEqual(report.verify()["prepared"]["Cleric"].count(["Raise Dead"]), 4)
        self.assertEqual(self.index["sources"], sha(report.PINS.read_bytes()))
        self.assertEqual(
            self.index["code"], {p.name: sha(p.read_bytes()) for p in report.HERE.glob("reclaim_*.py")}
        )
        self.assertEqual(self.index["maps"], {"primary": "square", "quarantined": {}})

    def test_signed_rows(self):
        from strength.adventure.live_pilot import sha

        files = self.index["files"]
        self.assertEqual(len(files), len({k for k, n, h in files}))
        for k, n, h in files:
            with self.subTest(k=k):
                self.assertEqual(sha((DATA / k).read_bytes()), h)
                self.assertEqual(len(read(k.split(".")[0])), n)

    def test_same_denominator_and_same_person(self):
        for row in read("exposure"):
            people = int(row["people"])
            self.assertLessEqual(int(row["hero"]), int(row["cases"]))
            for t in ("prior", "now"):
                self.assertEqual(sum(int(row[t + k]) for k in ("Dead", "Safe", "Unresolved")), people)
            self.assertEqual(
                int(row["priorDead"]) + int(row["extra"]) - int(row["averted"]), int(row["nowDead"])
            )
            if row["side"] == "outside":
                self.assertEqual(people, int(row["nowSafe"]))

    def test_witness_deadline(self):
        for row in read("casts"):
            a = Moment(int(row["lost"]), int(row["index"]))
            b = Moment(int(row["when"]), int(row["position"]))
            self.assertEqual(a.timely(b), row["method"] == life.QUICK)
            if not int(row["slot"]):
                self.assertEqual(row["member"], "Cleric")

    def test_personal_and_other_masks(self):
        for row in read("orders"):
            self.assertEqual(int(row["n"]), self.index["openings"][row["sample"]])
            self.assertEqual(int(row["selfSafe"]) + int(row["otherSafe"]), int(row["outside"]))
            self.assertEqual(int(row["selfDead"]) + int(row["otherDead"]), int(row["dead"]))
            self.assertLessEqual(int(row["returned"]), int(row["delivered"]))
            self.assertLessEqual(int(row["passed"]), int(row["outside"]))

    def test_offline_panel_uses_the_same_reference_and_unchanged_route_shares(self):
        from fractions import Fraction

        from strength.recovery_view import dataset

        weights = {v["path"]: Fraction(v["share"]) for v in read("weights")}
        panels = dataset()
        self.assertEqual(len(panels), 84)
        self.assertEqual({r["identity"] for r in read("net")}, {"Bard", "Wizard"})
        underlying = {}
        for v in read("orders"):
            key = "/".join(v[f] for f in ("sample", "mode", "plan", "choice"))
            underlying[key, v["path"]] = Fraction(100 * int(v["delivered"]), int(v["n"]))
        for key, row in panels.items():
            for (point, ref, mean, lo, hi), identity in zip(
                row["delivered"], ("Bard", "Wizard"), strict=True
            ):
                revenue = sum(
                    underlying[key, path] * w
                    for path, w in weights.items()
                    if path.startswith(identity + "/")
                )
                self.assertAlmostEqual(float(underlying[key, "Ref"]), ref, places=5)
                self.assertAlmostEqual(float(revenue), mean, places=5)
                self.assertAlmostEqual(mean - ref, point, places=5)
                self.assertLessEqual(lo, point)
                self.assertLessEqual(point, hi)

    def test_no_empty_intervention_in_normal_transport(self):
        with_body = {(x["sample"], x["path"], x["mode"]): x for x in read("paths") if x["plan"] == "carry"}
        for r in read("paths"):
            if r["plan"] != "continue":
                continue
            alt = with_body[r["sample"], r["path"], r["mode"]]
            for k in ("delivered", "returned", "outside", "dead"):
                self.assertEqual(alt[k], r[k])
            self.assertLessEqual(int(alt["home"]), int(alt["cached"]))
            self.assertLessEqual(int(alt["cached"]), int(alt["before"]))

    def test_no_automatic_damage_free_retry(self):
        attempts = read("attempts")
        self.assertTrue(any(int(r["damage"]) > 0 and int(r["delivered"]) > 0 for r in attempts))
        for row in attempts:
            self.assertLessEqual(int(row["casts"]), int(row["n"]))
            self.assertLessEqual(int(row["delivered"]), int(row["acquired"]))
            if row["policy"] != "slot":
                self.assertEqual(int(row["casts"]), 0)
            if row["policy"] == "resolve":
                self.assertEqual(int(row["contacts"]), 0)

    def test_comparison_does_not_reset_history(self):
        opp = read("opposite")
        self.assertEqual(self.index["opposite"], len(opp))
        self.assertEqual(self.index["both"], sum(int(r["both"]) for r in opp))
        for r in opp:
            self.assertLess((int(r["first"]) + int(r["second"])) * int(r["net"]), 0)
        self.assertEqual(
            sum(int(r["n"]) for r in read("history") if r["scope"].startswith("secure-reclaim-")),
            self.index["reversalChecks"],
        )
