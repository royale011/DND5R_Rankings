"""Actions must follow observed events. Keep the same inputs on both sides."""

import csv
import gzip
import json
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import enemy_decisions as policy
from strength.adventure import grid_policy
from strength.adventure import militia_confirm as fresh
from strength.adventure import militia_order as clock
from strength.adventure import militia_positions as grid
from strength.adventure import militia_replay as trials
from strength.adventure import militia_report as report
from strength.adventure.abveku import Encounter, Plan, dance, roll_attack, tape
from strength.adventure.chapter_hands import Hand, helpers
from strength.adventure.inquiry_cards import Seat
from strength.adventure.live_pilot import sha
from strength.adventure.militia_aid import Response, Triage
from strength.adventure.militia_hands import Aid
from strength.adventure.militia_pressure import advance
from strength.adventure.militia_saves import Reserve, reserve
from strength.adventure.social_roster import COLUMNS, actor
from strength.adventure.tier_three_cards import Entry
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/militia-20261219"
REF = Hand(Entry(Seat(actor([2] * len(COLUMNS), ()), 30, 2, 1, 2, wis_save=2)), 80, 16, 2, "Ref")
TEAM = (REF, *helpers(), REF)
CARDS = tuple(map(Aid, TEAM))


class Fixed:
    def __init__(self, values=None, default=10):
        self.values = values or {}
        self.default = default
        self.calls = []

    def d(self, name, n=20):
        self.calls.append(name)
        return min(n, self.values.get(name, self.default))

    def damage(self, name, n, faces):
        return self.values.get(name, n)


class First(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grids, cls.decision = grid.build()
        cls.panels = cls.grids[cls.decision["primary"]]
        cls.pack = cls.panels["packed-distant"]

    def scene(self, name):
        arm = trials.ARMS[name]
        return Encounter(self.panels[arm.plan.board], arm.plan)

    def test_every_grid_and_failure_policy(self):
        self.assertEqual(self.decision, {"primary": "square", "quarantined": {}})
        v = deepcopy(self.grids)
        v["square"]["packed-distant"]["positions"][0]["cover"][0] ^= True
        self.assertEqual(grid_policy.choose(v, grid.audit)["primary"], "alternating")
        v["alternating"]["packed-distant"]["moves"][0][0] = 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(v, grid.audit)
        self.assertTrue(self.pack["follow"][0]["cover"][3])
        self.assertFalse(self.panels["packed-closed"]["follow"][0]["cover"][3])
        self.assertEqual(
            [g["packed-distant"]["follow"][0]["reach"][2] for g in self.grids.values()], [10, 15]
        )

    def test_identical_perception_cannot_reveal_saves(self):
        def report_for(mask):
            return policy.observe(sight=7, moving=6, freeze=mask, down=0, threats=4)

        self.assertEqual(report_for(8), report_for(1))
        self.assertEqual(report_for(9).stopped, 0)
        self.assertEqual(report_for(4).stopped, 4)
        with self.assertRaises(ValueError):
            policy.Signs(7, 8, 0, 0)
        with self.assertRaises(ValueError):
            policy.Signs(7, 1, 1, 0)
        with self.assertRaises(ValueError):
            policy.target(self.pack, 0, 0, {"hp": 80, "save": 2})

    def test_visible_freeze_then_fall(self):
        r = self.scene("react").run(TEAM, tape(90))
        self.assertEqual(r.frozen, 8)
        self.assertEqual([x.target for x in r.attacks], [3, 3, 3, 1])
        self.assertEqual([x.critical for x in r.attacks], [True, True, True, False])
        self.assertTrue(r.attacks[2].fell)
        self.assertEqual((r.movement, r.attacks_after_down), (0, 1))
        for k in ("noSigns", "guideOnly", "continue", "old"):
            self.assertEqual(self.scene(k).run(TEAM, tape(90)).attacks[0].target, 1)
        plan = Plan(visible=7)
        s = Encounter(self.pack, plan).run(TEAM, tape(90))
        self.assertEqual(s.frozen, 8)
        self.assertNotIn(3, [v.target for v in s.attacks])

    def test_footwork_and_defenses(self):
        s = self.scene("staged").run(TEAM, Fixed())
        self.assertEqual(sum(x.moved for x in s.attacks), 5)
        self.assertFalse(s.attacks[0].critical)
        self.assertTrue(s.attacks[1].critical)
        self.assertFalse(any(x.critical for x in self.scene("noStep").run(TEAM, Fixed()).attacks))
        self.assertFalse(any(x.critical for x in self.scene("last").run(TEAM, Fixed()).attacks))
        state = self.scene("react").start(TEAM)
        p = state.people[0]
        params = {
            "disabled": True,
            "covered": False,
            "config": Plan(),
            "dice": Fixed(),
            "key": "x",
            "bonus": 9,
            "count": 2,
            "faces": 10,
            "flat": 5,
        }
        self.assertFalse(roll_attack(p, **params, adjacent=True, paralyzed=False)[1])
        self.assertFalse(roll_attack(p, **params, adjacent=False, paralyzed=True)[1])
        self.assertTrue(roll_attack(p, **params, adjacent=True, paralyzed=True)[1])

    def test_friendly_fire_is_not_costless(self):
        for k, num, exposed in (("left", 4, 0), ("leftRisk", 4, 1), ("crowd", 1, 0), ("crowdRisk", 4, 3)):
            r = self.scene(k).run(TEAM, Fixed(default=1))
            self.assertEqual((len(r.attacks), r.exposed), (num, exposed))
            self.assertEqual(r.dance_used, num == 4)
        p = trials.ARMS["crowd"].plan
        state = Encounter(self.panels[p.board], replace(p, active=False)).run(TEAM, Fixed())
        self.assertEqual(len(state.attacks), 4)
        self.assertFalse(state.dance_used)
        for k, claws, misses in (("waveRisk", 0, 2), ("earlyRisk", 4, 0), ("warned", 0, 0)):
            result = trials.run(self.scene(k), trials.ARMS[k], CARDS, Fixed(default=1))
            self.assertEqual((result["pincers"], result["alliesMiss"]), (claws, misses))
        with self.assertRaises(ValueError):
            trials.Arm(follow=True, first_pair=True)

    def test_legal_grapple_and_separate_daily_uses(self):
        scene = self.scene("wave")
        for cap in (0, 1, 2):
            v = advance(scene, CARDS, scene.start(TEAM), Fixed(), prefer_spell=True, budget=cap)
            self.assertEqual(v.casts, cap)
            self.assertEqual(v.stunned.bit_count(), cap)
            self.assertEqual(v.punches + v.casts, 2)
        v = advance(scene, CARDS, scene.start(TEAM), Fixed(default=1), budget=0)
        self.assertFalse(v.grabbed or v.punches)
        stale = advance(scene, CARDS, scene.start(TEAM), Fixed(), prefer_spell=True, coordinate=False)
        self.assertEqual((stale.casts, stale.stunned.bit_count()), (2, 1))
        self.assertFalse(stale.called)

    def test_stun_threshold_and_reaction_budget(self):
        scene = self.scene("warned")
        for hp in (150, 151):
            state = scene.start(TEAM)
            state.people[2].hp = hp
            state.people[2].h = state.people[2].h._replace(hp=hp)
            v = advance(scene, CARDS, state, Fixed(), hold=True, budget=1)
            self.assertEqual(v.called, {2})
            self.assertEqual((v.stunned, v.slowed), (4, 0) if hp == 150 else (0, 4))
        user = Aid(REF._replace(spells=("Counterspell",), slots=(0, 0, 2)), counter=5)
        for price, stock, n in (
            ("slot", 0, 1),
            ("fragments", 1, 0),
            ("fragments", 2, 1),
            ("rage", 0, 0),
            ("leyline", 0, 1),
        ):
            party = (user._replace(price=price, fragments=stock), *CARDS[1:])
            state = scene.start([a.hand for a in party])
            v = advance(scene, party, state, Fixed(default=1), hold=True)
            self.assertEqual((v.casts, v.attempts, v.blocked), (2, n, n))
            self.assertEqual(v.soul_cost, 2 if price == "fragments" and stock == 2 else 0)
            self.assertEqual(len(state.people[0].uses), int(price == "slot"))
        state = scene.start([user.hand, *TEAM[1:]])
        v = advance(scene, (user, *CARDS[1:]), state, Fixed({"counter/0/2": 20}, default=1), hold=True)
        self.assertEqual((v.attempts, v.blocked), (1, 0))

    def test_bonus_action_not_two_interventions(self):
        healer = Aid(REF._replace(spells=("Healing Word", "Lesser Restoration"), slots=(1, 1)), heal=4)
        cards = (healer, *CARDS[1:])
        for keep in (False, True):
            state = self.scene("react").start(tuple(x.hand for x in cards))
            state.frozen = 2
            if keep:
                state.people[1].hp = 0
            t = Triage(state, cards, self.pack, Fixed(default=20), Response()).play()
            self.assertEqual(len(t.ops), 1)
            self.assertEqual((t.revived, t.restored), (2, 0) if keep else (0, 2))
            self.assertEqual(t.acted, 13 if keep else 15)
            self.assertEqual(t.saved_actions, 0 if keep else 2)
            self.assertEqual(state.frozen, 0)
        # Death 20, rather than a late rescue, can restore a turn.
        s = self.scene("react").start(TEAM)
        s.people[1].hp = 0
        r = Triage(s, CARDS, self.pack, Fixed(default=20), Response()).play()
        self.assertEqual((r.acted, r.revived, r.saved_actions), (15, 2, 2))

    def test_flash_failures_obey_single_reaction_and_timing(self):
        s = self.scene("react").start(TEAM)
        s.reserve = Reserve(0, 5)
        dance(s, self.pack, Plan(), Fixed({"dance/0": 13, "dance/1": 13}))
        self.assertEqual(s.reserve.events, [("flash", "dance/0", 0, True)])
        self.assertFalse(s.people[0].reaction)
        self.assertEqual(s.frozen, 14)
        t = Triage(s, CARDS, self.pack, Fixed(default=13), Response()).play()
        self.assertEqual((s.reserve.remaining, s.frozen, t.acted), (3, 12, 1))
        s = self.scene("react").start(TEAM)
        s.reserve = Reserve(0, 5)
        dance(s, self.pack, Plan(), Fixed(default=1))
        t = Triage(s, CARDS, self.pack, Fixed(default=14), Response()).play()
        self.assertEqual(s.reserve.remaining, 4)
        self.assertEqual((s.frozen, t.acted), (15, 0))

    def test_reroll_pays_at_actual_level_even_if_already_disabled(self):
        for level, expected in ((1, 0), (8, 0), (10, 1), (13, 2)):
            cards = (CARDS[0]._replace(fighter=level), *CARDS[1:])
            state = self.scene("react").start(TEAM)
            state.reserve = reserve(cards, "normal")
            dice = Fixed(default=1)
            dance(state, self.pack, Plan(), dice)
            Triage(state, cards, self.pack, dice, Response()).play()
            self.assertEqual(sum(k.startswith("indomitable/") for k in dice.calls), expected)
            self.assertTrue(state.frozen & 1)
            self.assertIsNone(reserve(cards, "spent"))
        s = self.scene("react").start(TEAM)
        s.reserve = Reserve(10, 0)
        dance(s, self.pack, Plan(), Fixed({"dance/0": 15, "indomitable/dance/0": 3}))
        self.assertTrue(s.frozen & 1)
        self.assertTrue(s.people[0].reaction)

    def test_reference_probabilities(self):
        r = fresh.exact(TEAM, self.pack)
        self.assertEqual(r["switchOnSave"], F(63, 320))
        self.assertEqual(r["allDisabled"], F(27, 80))
        self.assertEqual(r["firstFourth"], F(3, 20))
        self.assertAlmostEqual(float(r["guardDown"]), 0.57557043)
        for ties, p in ((True, ".295855125"), (False, ".2464015625")):
            x = fresh.initiative(ties)
            self.assertEqual(x["dance"] + x["pair"], F(p))
            y = fresh.initiative(ties, False)
            self.assertEqual(y["dance"] + y["pair"], F(p))
            self.assertLess(y["dance"], x["dance"])

    def test_turn_stops_at_first_action(self):
        t = clock.trials(self.panels)["coordinate"]
        dice = Fixed({"initiative/2": 20}, default=1)
        r = clock.first(t, CARDS, dice)
        self.assertEqual((r["guide"], r["enemyGroups"], r["misses"]), (1, 0, 0))
        self.assertEqual(len(dice.calls), 6)
        seq = Fixed({"initiative/4": 16, "initiative/2": 20, "initiative/5": 13, "dance/2": 20}, default=1)
        r = clock.first(t, CARDS, seq)
        self.assertEqual((r["oneFirst"], r["guide"], r["misses"], r["casts"]), (1, 1, 0, 0))
        self.assertNotIn("pincer/0/0/hit", seq.calls)
        seq = Fixed({"initiative/4": 16, "initiative/2": 20, "initiative/5": 13, "again/2": 20}, default=1)
        r = clock.first(t, CARDS, seq)
        self.assertEqual((r["oneFirst"], r["noneOne"], r["casts"], r["misses"]), (1, 1, 1, 4))
        self.assertLess(seq.calls.index("again/2"), seq.calls.index("pincer/0/0/hit"))

    def test_masked_tie_and_eligibility(self):
        dice = Fixed({"initiative/4": 1, "initiative/5": 6, "initiative/2": 9})
        self.assertEqual(clock.sequence(CARDS, dice, clock.Opening()), (4, 5, 0, 1, 2, 3))
        self.assertEqual(clock.sequence(CARDS, dice, clock.Opening(ties=False)), (0, 1, 2, 3, 4, 5))
        early = Fixed({"initiative/4": 2, "initiative/guide": 20})
        self.assertEqual(clock.sequence(CARDS, early, clock.Opening(advocate=True))[0], 2)
        self.assertNotEqual(clock.sequence(CARDS, early, clock.Opening())[0], 2)

    def test_invalid_consumption_fails(self):
        v = trials.run(self.scene("react"), trials.ARMS["react"], CARDS, tape(90))
        report.validate(v, trials.ARMS["react"], 1)
        for edit in ({"flashes": 3}, {"pummels": 1}, {"own": 5}, {"stunned": 4}, {"missedButReady": 2}):
            with self.assertRaises(ValueError):
                report.validate({**v, **edit}, trials.ARMS["react"], 1)


class Published(TestCase):
    def test_replay_receipts(self):
        pins = report.verify()
        self.assertEqual(pins["count"], 47)
        meta = json.loads((DATA / "audit.json").read_bytes())
        self.assertIs(meta["rankEligible"], False)
        self.assertEqual(meta["records"], 1096)
        self.assertEqual(sha(report.PINS.read_bytes()), meta["sources"])
        for name, h in meta["script"].items():
            self.assertEqual(sha((report.HERE / name).read_bytes()), h, name)
        for name, n, h in meta["tables"]:
            self.assertEqual(sha((DATA / name).read_bytes()), h, name)
            reader = gzip.open if name.endswith("gz") else open
            with reader(DATA / name, "rt", encoding="utf-8-sig") as stream:
                self.assertEqual(sum(1 for _ in csv.reader(stream)) - 1, n, name)
        self.assertEqual(meta["geometry"], report.digest(grid.build()[0]))
        self.assertEqual(meta["cardPrices"], trials.SIGNATURE)
        self.assertEqual(meta["fresh"], list(fresh.SEEDS))
        self.assertEqual(meta["batches"], list(trials.BATCHES))
        self.assertTrue(set(meta["fresh"]).isdisjoint(meta["batches"]))

    def test_matched_comparisons_and_net(self):
        with (DATA / "directions.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        n = sum(int(v["opposite-up"]) + int(v["opposite-down"]) for v in rows)
        self.assertGreater(n, 0)
        with gzip.open(DATA / "opposite.csv.gz", "rt", encoding="utf-8-sig") as stream:
            for v in csv.DictReader(stream):
                self.assertEqual(int(v["own"]) - int(v["substitute"]), int(v["net"]))
                self.assertLess(int(v["own"]) * int(v["net"]), 0)
                n -= 1
        self.assertEqual(n, 0)
        with (DATA / "order.csv").open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                self.assertAlmostEqual(float(row["withTurn"]) + float(row["none"]), 100, places=5)
                if row["identity"] == "Ref":
                    self.assertTrue(all(float(v) == 0 for k, v in row.items() if k.endswith("Net")))
