"""Retain paired seats, contact evidence, payment, realistic travel and distinct outcomes."""

import csv
import gzip
import json
from collections import Counter
from copy import deepcopy
from itertools import combinations
from unittest import TestCase

from strength.adventure import grid_policy
from strength.adventure import watch_carry as carry
from strength.adventure import watch_day as day
from strength.adventure import watch_panels as panels
from strength.adventure import watch_report as report
from strength.adventure import watch_signal as signal
from strength.adventure import watch_swap as swap
from strength.adventure import watch_teams as teams
from strength.adventure import watch_track as track
from strength.adventure import watch_trail as trail
from strength.adventure.chapter_hands import helpers
from strength.adventure.fort_map import ray
from strength.adventure.fort_units import DANCER, Body, G, helper
from strength.adventure.live_pilot import sha
from strength.adventure.militia_hands import Aid
from strength.adventure.watch_cover import Cover
from strength.adventure.watch_join import Approach
from strength.adventure.watch_pursuit import Pursuit
from strength.adventure.watch_recovery import Care
from strength.adventure.watch_support import exact_walk, muster
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/lookout-20261219"


class Selection(TestCase):
    def test_universe_and_balanced_subset(self):
        for groups, r, s in ((teams.TRIOS, 66, 11), (panels.registered(), 6, 1)):
            self.assertEqual(len(groups), len(set(groups)))
            self.assertEqual(
                Counter(i for group in groups for i in group), Counter(dict.fromkeys(teams.CLASSES, r))
            )
            self.assertEqual(
                Counter(pair for group in groups for pair in combinations(group, 2)),
                Counter(dict.fromkeys(combinations(teams.CLASSES, 2), s)),
            )
        self.assertEqual(set(swap.roster(0)), set(teams.ORIGINAL[0]))
        self.assertEqual(set(swap.roster(7)), set(teams.ORIGINAL[1]))
        self.assertEqual(len({swap.roster(i) for i in range(8)}), 8)

    def test_all_24_seat_orders_and_one_change(self):
        options = {key: ((key, 10**12),) for key in teams.OPTIONS}
        for group in teams.ORIGINAL:
            for order in teams.POSITIONS:
                team, i = teams.arrange(group, "Wizard", options, 41, order)
                backup, j = teams.arrange(group, "Ref", options, 41, order)
                self.assertEqual(i, j)
                self.assertEqual([k for k in range(4) if team[k] != backup[k]], [i])
        for b in panels.BATCHES["approach"]:
            group = list(panels.schedule("approach", b))
            self.assertEqual(len({order for _, order, _ in group[:24]}), 24)
            self.assertEqual(set(Counter(v["all"] for _, _, v in group).values()), {2})
            self.assertEqual(set(Counter(v["balanced"] for _, _, v in group).values()), {22})
        self.assertFalse(set(day.BATCHES) & set(panels.BATCHES["fixed"]))

    def test_range_pair_by_coordinate_and_whole_batch_fallback(self):
        src, pick = signal.verify()
        self.assertEqual(pick["primary"], "square")
        self.assertEqual(len(src["square"]), 78)
        sample = deepcopy(src)
        sample["square"][120][0][1].reverse()
        self.assertEqual(grid_policy.choose(sample, signal.valid), pick)
        sample["square"][100][0][0][1] += 5
        self.assertEqual(grid_policy.choose(sample, signal.valid)["primary"], "alternating")
        sample["alternating"][200][1][2] += 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(sample, signal.valid)

    def test_floor_is_not_shared_across_boards(self):
        self.assertIsNone(ray((0, -65), (0, -6)))
        self.assertIsNotNone(ray((0, -65), (0, -6), signal.ROAD))
        self.assertIsNone(ray((0, -65), (0, -6)))
        layout, selection = track.verify()
        self.assertEqual(selection["quarantined"], {})
        self.assertEqual(min(row[7] for row in layout["square"]["rock"]["distances"][:4]), 50)
        self.assertEqual(len(layout["square"]["rock"]["paths"]), 648)
        for mode in grid_policy.MODES:
            self.assertEqual(exact_walk(mode, trail.TRACK, trail.CIVIL[2], 2, trail.CIVIL[2]), 0)
            with self.assertRaises(ValueError):
                exact_walk(mode, trail.TRACK, trail.CIVIL[2], 2, (-3, trail.ZERO + 12))

    def test_audible_is_not_visible(self):
        for seed in range(64):
            hill = signal.observe(seed, "hill")
            high = signal.observe(seed, "mountain")
            bend = signal.observe(seed, "bend")
            self.assertTrue(20 <= hill.seen <= 200 and hill.seen <= high.seen <= 400)
            self.assertEqual(bend.seen, 20)
            self.assertEqual(hill.heard, high.heard)
            self.assertEqual(hill.heard, signal.observe(seed, "hill", loud=False).heard * 5)
            self.assertEqual(signal.observe(seed, "hill", halved=True).pace, 20)
            self.assertEqual(signal.observe(seed, "mountain", good_road=True).pace, 30)
        self.assertEqual(signal.Route("hill", 100, 400, 70, 30, 0, 0).noise_first, 10)


class Road(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panels, cls.pick = day.fields()
        cls.guard, cls.guide = [helper(Aid(card)) for card in helpers()]

    def role(self, name, slots=()):
        base = self.guard
        hand = base.kit.origin.aid.hand._replace(cls=name, slots=slots)
        kit = base.kit._replace(origin=base.kit.origin._replace(aid=Aid(hand)))
        return base._replace(kit=kit, training=((name, 13),), dc=18)

    def crew(self):
        return self.guard, self.guide, self.guard, self.guard

    def test_declaration_respects_ammo_position_and_time(self):
        route = signal.Route("mountain", 300, 450, 60, 20, 70, 12)
        team = self.crew()
        f = Approach(team, 54, "square", self.panels["square"], route)
        f.commit()
        self.assertEqual((f.committed.actor, f.committed.range_ft), (1, 300))
        self.assertEqual(f.party[1].stock["ammo"], 20)
        self.assertEqual(f.clock.start, 0)
        old = Approach(team, 54, "square", self.panels["square"], route)
        old.party[1].stock["ammo"] = 0
        old.commit()
        self.assertLess(old.committed.range_ft, 300)
        self.assertGreater(old.start, 0)
        self.assertGreater(old.committed.elapsed, f.committed.elapsed)
        self.assertFalse(old.clock.acted)
        self.assertEqual(signal.formation(old.committed.range_ft), tuple(t.pos for t in old.party))
        with self.assertRaises(ValueError):
            old.commit()
        with self.assertRaises(ValueError):
            Approach(team, 1, "square", self.panels["square"], route).commit(same=305)

    def test_preparation_needs_a_window(self):
        for audible, cue in ((100, False), (500, True)):
            f = Approach(
                self.crew(),
                1,
                "square",
                self.panels["square"],
                signal.Route("hill", 100, audible, 80, 30, 0, 0),
                prep=True,
            )
            f.commit()
            self.assertEqual(f.rule.prepared, cue)
            self.assertFalse(f.clock.acted)
            self.assertEqual(f.committed.range_ft, 100)

    def test_injuries_and_patrol(self):
        g = trail.Ambush(self.crew(), 108, "square", self.panels["square"])
        self.assertEqual([q.hp for q in g.men], [46, 46, 45])
        self.assertEqual(g.enemy[DANCER].hp, 209)
        self.assertEqual([g.enemy[k].hp for k in G], [189, 189])
        self.assertEqual(g.enemy[DANCER].reach, 10)
        self.assertEqual(len(g.men[2].tiles), 4)
        self.assertGreater(muster(g), 0)
        self.assertFalse(g.dance(g.enemy[DANCER]))
        self.assertIn(g.play(), ("cleared", "incapacitated", "window"))
        self.assertEqual(len(set(g.queue)), 10)
        self.assertGreater(g.room.gate.hp, 0)

    def test_unconscious_is_not_a_fresh_party(self):
        g = trail.Ambush(self.crew(), 1, "square", self.panels["square"])
        g.finished = "cleared"
        p = g.team[2]
        p.life.harm(p.hp)
        with self.assertRaises(ValueError):
            carry.regroup(g)
        p.life.stabilize()
        row, t = day.junction(g, 0)
        self.assertIsNone(t)
        self.assertEqual((row["down"], row["split"], row["continued"]), (1, 1, 0))
        p.life.heal(1)
        self.assertIsNotNone(day.junction(g, 0)[1])

    def test_transfer_copies_only_owned_resources(self):
        p = Body(0, (0, 0), self.role("Cleric", (4, 3, 3, 3, 2, 1, 1)))
        p.available.add("Cure Wounds")
        p.pay("Cure Wounds", 1)
        p.life.harm(26)
        p.debit("ammo")
        q = carry.carry(p)
        self.assertEqual(carry.ledger(p), carry.ledger(q))
        q.life.heal(5)
        q.pay("Cure Wounds", 1)
        self.assertNotEqual(p.hp, q.hp)
        self.assertLess(q.slots[0], p.slots[0])
        self.assertEqual(len(p.used), 1)

    def test_prayer_not_a_long_rest(self):
        cards = (
            self.role("Cleric", (4, 3, 3, 3, 2, 1, 1)),
            self.role("Fighter"),
            self.role("Warlock", (0, 0, 0, 0, 3)),
            self.role("Monk"),
        )
        party = [Body(i, (i % 2, i // 2), v) for i, v in enumerate(cards)]
        for q in party:
            q.life.harm(q.hp - 3)
        party[1].debit("surge")
        party[1].debit("wind", 3)
        party[1].debit("reroll")
        party[2].available.add("Hex")
        party[2].pay("Hex", 1)
        party[3].debit("focus", 5)
        care = Care(party, 13)
        care.apply("prayer")
        self.assertEqual(care.count["prayer"], 1)
        self.assertEqual(len(care.targets), 4)
        self.assertEqual(party[1].stock["surge"], 1)
        self.assertEqual(party[1].stock["reroll"], 1)
        self.assertEqual(party[2].slots[4], 3)
        self.assertEqual(party[2].refilled, [5])
        self.assertEqual(party[3].stock["focus"], 13)
        self.assertLessEqual(care.count["spentDice"], 52)
        with self.assertRaises(ValueError):
            care.prayer(party[0])
        party[2].slots[4] += 1
        with self.assertRaises(ValueError):
            party[2].check()

    def test_tower_door_and_flight_expiry(self):
        r = signal.Route("hill", 100, 100, 50, 30, 70, 0)
        g = Pursuit(self.crew(), 123, "square", self.panels["square"], r)
        g.commit()
        g.escorts = []
        g.patrol = {}
        g.station.roof_reason = "cleared"
        g.release_roof()
        mage = g.enemy["Omina"]
        mage.entry_delay = 0
        g.party[0].pos = (-4, 3)
        self.assertTrue(g.arrivals(mage))
        self.assertEqual(mage.pos, (-5, 3))
        self.assertNotEqual(mage.pos, g.party[0].pos)
        g.audit()
        g.flier = "Garos"
        g.tick = g.start + 101 - g.committed.elapsed
        g.arrivals(g.enemy["Garos"])
        self.assertEqual(g.record["fly"], 0)

    def test_patrol_cannot_be_saved_and_dead(self):
        g = trail.Ambush(self.crew(), 100, "square", self.panels["square"])
        for q in g.men:
            q.life.prone = False
        f = Cover(self.crew(), 100, "square", self.panels["square"], signal.observe(100, "hill"))
        f.commit()
        f.station.trail_alive = frozenset(trail.TRAIL)
        f.escort(g)
        self.assertEqual(len(f.escorts[2].tiles), 4)
        f.escorts[1].life.kill("injury")
        f.account()
        self.assertEqual(f.station.trail_dead, {trail.TRAIL[1]})
        self.assertFalse(f.station.trail_alive & f.station.trail_dead)
        self.assertEqual(g.men[1].hp, 46)
        f.station.report()


class Receipt(TestCase):
    def test_sources_coverage_and_manifest(self):
        audit = json.loads((DATA / "audit.json").read_bytes())
        self.assertFalse(audit["rankEligible"])
        self.assertEqual(audit["selection"]["primary"], "square")
        self.assertEqual(len(report.verify()["runs"]), 9)
        self.assertEqual(audit["source"], sha(report.PINS.read_bytes()))
        for name, h in audit["program"].items():
            self.assertEqual(sha((report.HERE / name).read_bytes()), h, name)
        for name, n, h in audit["files"]:
            raw = (DATA / name).read_bytes()
            self.assertEqual(sha(raw), h, name)
            plain = gzip.decompress(raw) if name.endswith(".gz") else raw
            self.assertEqual(len(list(csv.DictReader(plain.decode("utf-8-sig").splitlines()))), n)

    def test_ledger_counts_and_history(self):
        with (DATA / "orders.csv").open(encoding="utf-8-sig") as f:
            rows = [
                r
                for r in csv.DictReader(f)
                if r["mode"] == "square"
                and r["type"] == "tested"
                and r["air"] == "closed"
                and r["group"] == "all"
            ]
        self.assertEqual(len(rows), 3)
        for r in rows:
            self.assertEqual(int(r["arrivals"]), 1415)
            self.assertEqual(int(r["opened"]), 10 + int(r["onlyHere"]) - int(r["onlyAlone"]))
            self.assertLessEqual(int(r["patrolLoss"]) + int(r["departed"]), int(r["sent"]))
        with (DATA / "history.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        with report.HISTORY.open(encoding="utf-8-sig") as f:
            earlier = list(csv.DictReader(f))
        self.assertEqual(rows[: len(earlier)], earlier)
        for r in rows[len(earlier) :]:
            self.assertEqual(sum(int(r[k]) for k in report.LABELS), int(r["n"]))

    def test_paid_and_unavailable_examples(self):
        from strength.adventure import watch_examples as examples

        history = json.loads((DATA / "examples.json").read_bytes())
        self.assertEqual(history["program"], sha(report.HERE.joinpath("watch_examples.py").read_bytes()))
        self.assertFalse(history["rating"])
        self.assertEqual([(a["seed"], a["name"]) for a, b in history["pairs"]], list(examples.CASES))
        for a, b in history["pairs"]:
            self.assertEqual(a["seat"], b["seat"])
            self.assertEqual(b["name"], "Ref")
            i = a["seat"]
            self.assertEqual([j for j, t in enumerate(a["participants"]) if t != b["participants"][j]], [i])
            self.assertEqual(a["road"]["continued"], 1)
            self.assertEqual(b["road"]["continued"], 0)
            self.assertNotIn("orders", b)
        a, b = history["pairs"][0]
        self.assertEqual(
            (a["care"]["prayer"]["spentDice"], a["care"]["prayer"]["surge"], a["care"]["prayer"]["focus"]),
            (27, 1, 6),
        )
        self.assertEqual(b["road"]["split"], 1)
        self.assertEqual([a["care"][t]["opened"] for t in ("raw", "treat", "prayer")], [0, 0, 1])

    def test_full_cycle_preserves_first_block_and_equal_cost(self):
        from strength.adventure import watch_check as confirm
        from strength.adventure import watch_cycle as run

        receipt = json.loads((DATA / "check.json").read_bytes())
        self.assertFalse(receipt["rankEligible"])
        self.assertEqual(receipt["verified"], confirm.HASH)
        self.assertEqual(receipt["batches"], list(run.BATCHES))
        for path, h in receipt["program"].items():
            self.assertEqual(sha((report.HERE / path).read_bytes()), h)
        for filename, _, h in receipt["files"]:
            self.assertEqual(sha((DATA / filename).read_bytes()), h)
        for b in run.BATCHES:
            rows = list(run.schedule(b))
            self.assertEqual(len(rows), 286)
            self.assertEqual(len({v[2] for v in rows}), 286)
            self.assertEqual(set(Counter(v[3] for v in rows).values()), {11})
            self.assertTrue(all(full == repeated for _, _, full, repeated in rows[:26]))
            for j in range(1, 23):
                self.assertEqual(
                    set(Counter(q for _, _, t, _ in rows[: 13 * j] for q in t).values()), {3 * j}
                )
        with self.assertRaises(ValueError):
            confirm.summarize([], ("square", "alternating"))

    def test_upper_and_lower_orders_all_account_for_real_lives(self):
        with (DATA / "confirmation.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 12)
        for r in rows:
            self.assertEqual(int(r["n"]), 13 * int(r["refN"]))
            self.assertLessEqual(int(r["patrolLoss"]), int(r["sent"]))
            self.assertLessEqual(int(r["opened"]), int(r["roof"]))
            if r["response"] == "alone":
                self.assertEqual(int(r["sent"]), 0)
            other = next(
                t
                for t in rows
                if t["mode"] == r["mode"] and t["sample"] == r["sample"] and t["response"] == "alone"
            )
            self.assertEqual(other["continued"], r["continued"])
            self.assertEqual(
                int(r["opened"]) - int(other["opened"]), int(r["onlyHere"]) - int(r["onlyAlone"])
            )

    def test_one_pending_opening_is_never_multiple_openings(self):
        for study, unresolved, standing in (("support", 655, 15), ("pursuit", 14, 2), ("cover", 3, 3)):
            with (DATA / (study + ".csv")).open(encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            for x in rows:
                self.assertLessEqual(int(x["standingWindow"]), int(x["window"]))
            escort = [x for x in rows if x["arm"] == "escort"]
            self.assertEqual(sum(int(r["window"]) for r in escort), unresolved)
            self.assertEqual(sum(int(r["standingWindow"]) for r in escort), standing)
