"""Check encounter boundaries with explicit rolls, including cost and failure paths."""

import csv
import gzip
import json
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import chapter_replay as batch
from strength.adventure import chapter_trials as report
from strength.adventure import grid_policy, ironrot_grid, ironrot_paths
from strength.adventure import ironrot_approach as road
from strength.adventure import landro_return as exit_room
from strength.adventure import militia_exchange as battle
from strength.adventure.chapter_hands import Hand, helpers
from strength.adventure.inquiry_cards import Seat
from strength.adventure.live_pilot import sha
from strength.adventure.social_roster import COLUMNS, actor
from strength.adventure.tier_three_cards import Entry
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/ironrot-20261219"
REF = Hand(Entry(Seat(actor([2] * len(COLUMNS), ()), 30, 2, 1, 2, wis_save=2)), 80, 16, 2, "Ref")
TEAM = (REF, *helpers(), REF)
PRIMARY = exit_room.Opening()


class Fixed:
    def __init__(self, roll=18):
        self.roll = roll
        self.calls = []

    def number(self, key, faces):
        self.calls.append(key)
        return min(self.roll, faces)

    def dice(self, key, n, faces):
        self.calls.append(key)
        return n


class Approach(TestCase):
    def test_distance_and_encounters(self):
        direct = road.itinerary(("portal", "Ialos", "Landro"))
        self.assertFalse(direct["allTravelContacts"])
        self.assertFalse(direct["metBothBeforeIalos"])
        full = road.itinerary(("portal", "camp", "Ialos", "Landro"))
        self.assertTrue(full["allTravelContacts"] and full["metBothBeforeIalos"])
        self.assertEqual(len(road.itinerary(("portal", "wreck", "camp", "Ialos", "Landro"))["events"]), 3)
        with self.assertRaises(ValueError):
            road.itinerary(("portal", "camp", "camp", "Ialos", "Landro"))
        easy = dict(road.legs(F(1), 3))
        self.assertEqual(sum(w for h, w in easy.items() if h <= 8), F(28, 4096))
        self.assertEqual(sum(h * w for h, w in easy.items()), 15)
        self.assertEqual(sum(h * w for h, w in road.legs(F(0), 3, 2)), 35)
        m = road.calibrate(TEAM)
        self.assertEqual(m["hours"], F("23.6625"))

    def test_interrupted_recovery(self):
        def rest(since, n, interruptions, inside=True):
            return road.rest(
                since_previous=since, hours=n, interruptions=interruptions, inside=inside, glaive=True
            )

        self.assertEqual(rest(15, 10, 1), "too-early")
        self.assertEqual(rest(16, 8, 0), "needs-interruption")
        self.assertEqual(rest(16, 8, 1), "unfinished")
        self.assertEqual(rest(16, 9, 1), "completed")
        self.assertEqual(rest(16, 8, 0, False), "completed")

    def test_no_invented_ring_or_tuning(self):
        b = road.Bargain(True, True, True, True, True, True)
        self.assertTrue(b.settle(ring_offered=False, keep="neither")["peace"])
        award = b.settle(ring_offered=True, keep="art")
        self.assertTrue(award["art"] and not award["ring"])
        self.assertTrue(award["barrierWarning"] and award["shutdownWarning"])
        self.assertFalse(replace(b, heard_need=False).settle(ring_offered=False, keep="neither")["peace"])
        args = {"received": True, "free_slot": True, "identified": False}
        self.assertFalse(road.equip_ring(quiet_hours=1, **args))
        self.assertTrue(road.equip_ring(quiet_hours=2, **args))
        self.assertFalse(road.tune(piece=True, working=False, permission=True, contact=True))
        self.assertTrue(road.tune(piece=True, working=True, permission=True, contact=True))

    def test_broken_rod_and_footprints(self):
        self.assertEqual(road.gates(origin=(1, 2), occupied=set()), ())
        self.assertTrue(road.gates(origin=(1, 2), occupied=set(), dais=False))
        p = road.Rod(2, True, False)
        legal = {"near": 10, "far": 500, "visible": True, "clear": True, "ground": True, "action": True}
        used = p.gate(**legal)
        for item in (used, road.Rod(3, True, False), road.Rod(2, False, False)):
            with self.assertRaises(ValueError):
                item.gate(**legal)
        self.assertEqual(used.new_dawn(), p)
        for k in ("visible", "clear", "ground", "action"):
            with self.assertRaises(ValueError):
                p.gate(**(legal | {k: False}))
        with self.assertRaises(ValueError):
            p.gate(**(legal | {"far": 505}))


class OpeningAttack(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layouts, cls.pick = ironrot_grid.trial()
        cls.packed = cls.layouts["square"]["packed-5"]

    def test_proximity_critical(self):
        self.assertEqual(battle.assault(False, 5), battle.assault(False, 10))
        self.assertGreater(battle.assault(True, 5)[0], battle.assault(True, 10)[0])
        self.assertAlmostEqual(float(battle.run(TEAM, self.packed)["down"]), 0.00412, places=5)
        self.assertAlmostEqual(float(battle.run(TEAM, self.packed, first=True)["down"]), 0.57557, places=5)
        self.assertAlmostEqual(
            float(battle.run(TEAM, self.layouts["square"]["packed-10"], first=True)["down"]), 0.0184, places=4
        )
        self.assertEqual(battle.run(TEAM, self.packed)["allFrozen"], F("0.3375"))

    def test_whole_grid_and_ally_distance(self):
        self.assertEqual(self.pick["primary"], "square")
        self.assertEqual(self.layouts["square"]["flank-5"]["distances"], [15, 5, 20, 20])
        self.assertEqual(self.layouts["alternating"]["flank-5"]["distances"], [20, 5, 25, 25])
        self.assertEqual(battle.run(TEAM, self.layouts["alternating"]["flank-5"])["allFrozen"], 0)
        self.assertTrue(all(n > 20 for n in self.packed["other"]))
        bad = deepcopy(self.layouts)
        bad["square"]["packed-10"]["reach"] = 5
        self.assertEqual(grid_policy.choose(bad, ironrot_grid.audit)["primary"], "alternating")
        bad["alternating"]["packed-5"]["feet"] = 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(bad, ironrot_grid.audit)

    def test_timing_and_cost(self):
        healer = REF._replace(spells=("Lesser Restoration",), slots=(0, 1))
        team = (healer, *TEAM[1:])
        early = battle.run(team, self.packed)
        late = battle.run(team, self.packed, order=(1, 2, 3, 0))
        control = battle.run(team, self.packed, permit=False)
        self.assertGreater(early["actions"], late["actions"])
        self.assertEqual(late["actions"], control["actions"])
        self.assertLess(late["stillFrozen"], control["stillFrozen"])
        self.assertEqual(early["slotLevels"], 2 * early["cures"])
        self.assertEqual(control["cures"], 0)
        self.assertEqual(battle.run((healer._replace(slots=(1, 0)), *TEAM[1:]), self.packed), control)
        self.assertEqual(battle.run(team, self.layouts["square"]["back-5"])["cures"], 0)

    def test_incapacitated_aura(self):
        team = battle.watches((REF._replace(aura=4), *TEAM[1:]))
        links = self.packed["links"]
        self.assertEqual(battle.modifiers(team, links, 0)[1], 5)
        self.assertEqual(battle.modifiers(team, links, 1)[1], 1)
        self.assertEqual(battle.modifiers(team, links, 1)[0], -2)


class Recovery(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes, _ = ironrot_paths.build()
        cls.lane = cls.routes["square"]["85"]

    def test_independent_distance_prices(self):
        self.assertEqual(self.routes["square"], self.routes["alternating"])
        bad = deepcopy(self.routes)
        bad["square"]["85"][0]["costs"][1] = 0
        self.assertEqual(grid_policy.choose(bad, ironrot_paths.audit)["primary"], "alternating")
        for i in range(4):
            self.assertEqual(self.lane[i]["steps"].count("shaft"), 17)
            self.assertEqual(self.lane[i]["steps"][-1], "outside")

    def test_one_rope_and_real_knots(self):
        group = [exit_room.Player(h, h.hp) for h in TEAM]
        self.assertEqual(exit_room.tie(group, 85, PRIMARY, Fixed()), (True, 2))
        self.assertEqual(exit_room.tie(group, 85, PRIMARY, Fixed(1)), (False, 6))
        self.assertEqual(exit_room.tie(group, 100, PRIMARY, Fixed()), (False, 0))
        self.assertEqual(exit_room.tie(group, 100, replace(PRIMARY, short_drop=True), Fixed()), (True, 2))
        self.assertEqual(exit_room.tie(group, 85, replace(PRIMARY, anchor=False), Fixed()), (False, 0))

    def test_no_second_check_below_the_rope(self):
        group = [exit_room.Player(h, h.hp) for h in TEAM]
        # Seat 0 was the least athletic and reached the base. Seat 1 can now use the line.
        weaker = REF._replace(entry=Entry(REF.entry.seat._replace(actor=actor([0] * len(COLUMNS), ()))))
        group[0] = exit_room.Player(weaker, 80)
        group[0].path = self.lane[0]["steps"].index("rubble")
        rng = Fixed(1)
        out, _ = exit_room.leave(group, self.lane, replace(PRIMARY, reuse=True), rng, True, 0, False)
        self.assertIn(0, out)
        self.assertFalse(any(k.startswith("wall/0/") for k in rng.calls))
        self.assertIn(1, out)

    def test_reaction_and_damage(self):
        monk = exit_room.Player(REF._replace(cls="Monk", running=True), 50)
        monk.fall(40)
        self.assertEqual((monk.hp, monk.reaction), (50, False))
        monk.fall(10)
        self.assertEqual(monk.hp, 40)
        hero = exit_room.Player(REF._replace(nine_lives=True), 3)
        hero.harm(5)
        self.assertEqual((hero.hp, hero.lives), (1, 8))
        caster = exit_room.Player(REF._replace(slots=(2,), spells=("Feather Fall",)), 50)
        self.assertTrue(caster.spend("Feather Fall", 1, reaction=True))
        self.assertFalse(caster.spend("Feather Fall", 1, reaction=True))
        self.assertEqual(caster.slots, [1])

    def test_funding_before_and_after_removal(self):
        warlock = REF._replace(
            entry=Entry(REF.entry.seat, 5, 5, "pact", 3),
            slots=(0, 0, 0, 0, 3),
            spells=("Dispel Magic", "Feather Fall"),
        )
        group = [exit_room.Player(h, h.hp) for h in (warlock, *TEAM[1:])]
        self.assertIsNone(exit_room.feather_plan(group))
        group[1].ring = True
        self.assertEqual(exit_room.feather_plan(group), 0)
        self.assertIsNone(exit_room.feather_plan(group, paying=0))
        plan = replace(PRIMARY, descent="feather", reserve=True)
        exit_room.acquire(group, plan, Fixed())
        self.assertEqual(group[0].slots[-1], 3)
        group[3] = exit_room.Player(
            REF._replace(
                entry=Entry(REF.entry.seat, 4, 3, "ordinary", 1)._replace(
                    seat=REF.entry.seat._replace(escape=((), (0, 0, 1), False))
                ),
                slots=(0, 0, 1),
                spells=("Dispel Magic",),
            ),
            80,
        )
        exit_room.acquire(group, plan, Fixed())
        self.assertEqual(group[3].slots[-1], 0)
        self.assertEqual(group[0].slots[-1], 3)
        exit_room.acquire(group, PRIMARY, Fixed())
        self.assertIsNone(exit_room.feather_plan(group))

    def test_recover_only_if_reached(self):
        for policy, outcome in ((False, False), (True, True)):
            g = [exit_room.Player(h, h.hp) for h in TEAM]
            g[0].hp = 0
            g[0].carry = True
            exit_room.leave(g, self.lane, replace(PRIMARY, recover=policy), Fixed(), True, 0, True)
            self.assertEqual(any(p.carry for p in g[1:]), outcome)
            if policy:
                self.assertTrue(g[1].carry)

    def test_dice_are_independent_of_order(self):
        a = exit_room.Stream(77)
        x = a.number("defense", 20)
        a.number("other", 20)
        self.assertEqual(x, a.number("defense", 20))
        self.assertEqual(x, exit_room.Stream(77).number("defense", 20))
        for seed in range(6):
            row = exit_room.replay(TEAM, self.lane, PRIMARY, seed)
            fixed = exit_room.replay(TEAM, self.lane, replace(PRIMARY, exhausted=True), seed)
            self.assertEqual(row, fixed)


class Files(TestCase):
    def test_source_and_data(self):
        report.verify()
        v = json.loads((DATA / "audit.json").read_bytes())
        self.assertEqual(v["seeds"], list(batch.BATCHES))
        self.assertFalse(v["rankEligible"])
        self.assertEqual(v["sources"], sha(report.PINS.read_bytes()))
        for f, h in v["script"].items():
            self.assertEqual(sha((report.HERE / f).read_bytes()), h)
        for f, n, h in v["tables"]:
            self.assertEqual(sha((DATA / f).read_bytes()), h)
            with (gzip.open if f.endswith(".gz") else open)(DATA / f, "rt", encoding="utf-8-sig") as inp:
                self.assertEqual(sum(1 for _ in csv.DictReader(inp)), n)

    def test_outcomes_and_no_free_actions(self):
        with gzip.open(DATA / "counts.csv.gz", "rt", encoding="utf-8-sig") as stream:
            seen = set()
            for r in csv.DictReader(stream):
                key = tuple(r[k] for k in ("identity", "variant", "anchor", "batch", "condition"))
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertTrue(
                    0
                    <= int(r["allOut"])
                    <= int(r["rodOut"])
                    <= int(r["collected"])
                    <= int(r["trigger"])
                    <= 128
                )
                self.assertEqual(int(r["ownOut"]) + int(r["othersOut"]), int(r["outside"]))
                self.assertEqual(int(r["ownDown"]) + int(r["othersDown"]), int(r["down"]))
                self.assertGreaterEqual(
                    int(r["slots"]), sum(int(r[k]) for k in ("dispels", "fly", "shields", "feather"))
                )
                if r["condition"] == "noSlots":
                    self.assertEqual(r["slots"], "0")
            self.assertEqual(len(seen), 1096 * 2 * len(batch.CONDITIONS))
