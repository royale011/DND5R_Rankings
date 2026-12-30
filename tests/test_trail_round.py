"""The first available move is not retroactive. Test actual deadlines and alternative help."""

import csv
import gzip
import json
from fractions import Fraction as F
from unittest import TestCase

from strength.adventure import trail_reach as moving
from strength.adventure import trail_report as report
from strength.adventure.abveku import tape
from strength.adventure.chapter_hands import Hand, helpers
from strength.adventure.inquiry_cards import Seat
from strength.adventure.militia_hands import Aid
from strength.adventure.social_roster import COLUMNS, actor
from strength.adventure.tier_three_cards import Entry
from strength.adventure.trail_after import exact, follow
from strength.adventure.trail_cards import Supply
from strength.adventure.trail_handoff import threshold
from strength.adventure.trail_line import Arrival, Conditions, Defenders
from strength.adventure.trail_paths import prepare
from strength.adventure.trail_round import Field, Round, scenario
from strength.storage import ROOT

HERE = ROOT / "docs/work-notes/trail-20261219"
SEAT = Seat(actor([2] * len(COLUMNS), ()), 30, 2, 1, 2, wis_save=2)
REF = Hand(Entry(SEAT), 80, 16, 2, "Ref")
KIT = tuple(Supply(Aid(h)) for h in (REF, *helpers(), REF))


class Dice:
    def __init__(self, values=None, default=10):
        self.v = values or {}
        self.default = default

    def d(self, key, n=20):
        return min(self.v.get(key, self.default), n)

    def damage(self, key, n, faces):
        return self.v.get(key, n)


class Timing(TestCase):
    def test_late_in_order_not_by_choice(self):
        clock = Arrival()
        line = Defenders(Conditions(), Dice())
        clock.turn(0, available=False, commit=False)
        clock.turn(1, available=False, commit=False)
        line.hurt(0, 21)
        clock.turn(2, available=True, commit=True)
        clock.divert(5)
        clock.finish(line)
        self.assertEqual((clock.lost, clock.skipped, clock.offer), (2, 0, (0, 2)))
        self.assertTrue(clock.prompt and clock.personal_prompt)
        self.assertEqual(line.hp, [25, 46, 45])
        with self.assertRaises(ValueError):
            clock.divert(5)

    def test_different_actors_can_coexist(self):
        a = Arrival()
        a.turn(0, available=True, commit=False)
        a.turn(2, available=True, commit=True)
        self.assertTrue(a.personal_prompt)
        self.assertFalse(a.prompt)
        self.assertEqual(a.passed_by, {0})
        with self.assertRaises(ValueError):
            Arrival().divert(4)
        with self.assertRaises(ValueError):
            Arrival().turn(0, available=False, commit=True)

    def test_unopposed_deadline_applies_even_to_involuntary_absence(self):
        for mode in (True, False):
            line = Defenders(Conditions(saves=mode), Dice())
            a = Arrival()
            for _ in range(2):
                a.turn(1, available=False, commit=False)
                a.finish(line)
            self.assertEqual((line.dead, line.hp), (3, [0, 0, 45]))
            a.seen(1)
            a.finish(line)
            self.assertTrue(a.prompt)
            self.assertEqual(line.hp, [0, 0, 45])
            no = Arrival()
            no.rounds = 2
            no.finish(line)
            self.assertEqual(line.dead, 7)

    def test_can_never_resurrect_with_ordinary_healing(self):
        d = Defenders(Conditions(), Dice())
        d.hurt(0, 46)
        self.assertEqual(d.dead, 1)
        with self.assertRaises(ValueError):
            d.recovery(0, 10, "word")
        grants = Defenders(Conditions(saves=True), Dice())
        grants.hurt(0, 46)
        grants.recovery(0, 99, "word")
        self.assertEqual(grants.hp[0], 65)
        grants.hurt(0, 130)
        self.assertEqual(grants.dead, 1)


class Contact(TestCase):
    @classmethod
    def setUpClass(cls):
        b, f, p, c = prepare()
        cls.world = Field(b[c["primary"]], f[c["primary"]])
        cls.paths = p
        cls.choice = c
        cls.board = f["square"][0]
        cls.plans = scenario()

    def game(self, tag="quiet", seed=7312070000, team=KIT, **kw):
        return Round(self.world, team, tape(seed), self.plans[tag], debug=True, **kw)

    def test_explicit_commitment_no_actions_no_free_arrow(self):
        g = self.game("open")
        r = g.play()
        self.assertEqual((r["noPartyTurn"], r["prompt"], r["redirected"], r["bows"]), (1, 1, 3, 0))
        self.assertEqual(g.line.hp, [46, 46, 45])

    def test_same_damage_kept_even_when_arrow_misses(self):
        first = self.game()
        wait = self.game("guide")
        a, b = first.play(), wait.play()
        self.assertTrue(first.arrive.personal_prompt and wait.arrive.personal_prompt)
        self.assertEqual((a["prompt"], b["delayed"]), (1, 1))
        self.assertEqual(first.arrive.offer, wait.arrive.offer)
        self.assertEqual((first.line.hp, wait.line.hp), ([29, 46, 45], [29, 0, 45]))
        self.assertEqual(first.arrive.redirected, [5, 6])
        self.assertEqual(first.relief.arrows[3], 19)
        self.assertEqual(wait.relief.arrows[2], 19)
        self.assertIn(("arrow", 3, 12), first.line.log)

    def test_earliest_turn_can_be_skipped_only_if_able(self):
        order = (0, 2, 4, 5, 1, 3, 6, 7)
        g = Round(self.world, KIT, Dice(), Conditions(stunned=(0,)), order=order)
        r = g.play()
        self.assertEqual((r["prompt"], r["blocked"], g.arrive.exposed), (1, 1, (0, 2)))
        self.assertEqual(r["falls"], 0)
        with self.assertRaises(ValueError):
            Conditions(stunned=(0, 0))

    def test_dead_and_dying_look_identical_until_treated(self):
        hand = REF._replace(cls="Cleric", spells=("Healing Word",), slots=(1,))
        team = (Supply(Aid(hand, heal=5)), *KIT[1:])
        games = [self.game(t, 7312070001, team) for t in ("quiet", "quietSaves", "knownDead")]
        a, b, c = (game.play() for game in games)
        self.assertEqual(len({g.line.before for g in games}), 1)
        self.assertEqual(games[0].line.before, (15, 0, 45))
        self.assertEqual((a["wasted"], a["slots"], a["lost"]), (1, 1, 1))
        self.assertEqual((b["helpedUp"], b["slots"], b["veteranB"]), (1, 1, 10))
        self.assertEqual((c["wasted"], c["slots"]), (0, 0))

    def test_single_cast_covers_both_groups(self):
        s = REF._replace(cls="Bard", spells=("Mass Healing Word", "Magic Missile"), slots=(2, 0, 1))
        group = (Supply(Aid(s, mass=4)), *KIT[1:])
        g = Round(self.world, group, Dice(), Conditions(saves=True))
        g.line.hurt(1, 46)
        g.state.people[2].hp = 0
        g.relief.act(0, (2, 3, 1), g.board)
        self.assertEqual(g.state.people[0].uses, [("Mass Healing Word", 3)])
        self.assertTrue(g.line.hp[1] > 0 and g.state.people[2].hp > 0)
        self.assertEqual(g.relief.heals, 1)

    def test_applied_twice_only_after_refresh(self):
        line = Defenders(Conditions(), Dice(default=6))
        self.assertFalse(line.strike(0, 0, self.board, "a"))
        self.assertTrue(line.strike(0, 0, self.board, "b"))
        self.assertEqual((line.parries, line.blocks), (1, 1))
        line.turn(0, self.board)
        self.assertFalse(line.strike(0, 0, self.board, "c"))
        self.assertEqual(line.blocks, 2)

    def test_avoid_collateral_or_pay_for_it(self):
        local = Defenders(Conditions(), Dice(default=1))
        local.dancer(self.board)
        self.assertEqual((local.claws, local.friendly), (1, 0))
        risk = Defenders(Conditions(risk=True), Dice(default=1))
        risk.dancer(self.board)
        risk.pair(self.board)
        self.assertEqual((risk.claws, risk.friendly, risk.pincers), (4, 2, 0))
        self.assertEqual(risk.frozen, 7)
        with self.assertRaises(ValueError):
            risk.pair(self.board)

    def test_remaining_saves_follow_actual_count(self):
        self.assertEqual(exact(), F(4761, 8000))
        g = Round(self.world, KIT, Dice(default=9), Conditions(saves=True))
        g.arrive.seen()
        g.arrive.finish(g.line)
        g.line.hurt(1, 46)
        g.line.fails[1] = 2
        self.assertEqual(follow(g, False)["out"], 1)
        self.assertEqual(g.line.fails[1], 2)
        g.dice = Dice(default=20)
        self.assertEqual(follow(g, False)["awake"], 3)
        self.assertEqual(g.line.hp[1], 0)

    def test_moving_does_not_refresh_both_abilities(self):
        self.assertFalse(self.choice["quarantined"])
        for mode in ("square", "alternating"):
            p = self.paths[mode]
            self.assertEqual([t["feet"] for t in p[0][0]], [50, 55, 60])
            self.assertIsNone(moving.plan(Aid(REF), p[0], [1]))
            self.assertIsNone(moving.plan(Aid(REF, pool=65), p[1], [0]))
            self.assertEqual(moving.plan(Aid(REF, pool=65), p[0], [1]).payment, "dash")
            self.assertEqual(moving.plan(Aid(REF, fighter=10), p[0], [1]).payment, "surge")
            self.assertIsNone(moving.plan(Aid(REF, fighter=10), p[0], [1], spent=True))
            monk = REF._replace(entry=Entry(SEAT._replace(speed=50, swift=True)))
            self.assertEqual(moving.plan(Aid(monk), p[1], [2], monk=True).payment, "focus")
            self.assertIsNone(moving.plan(Aid(monk), p[1], [2], monk=True, spent=True))

    def test_lay_on_hands_moves_the_aura_and_spends_pool(self):
        hand = REF._replace(cls="Paladin", aura=5)
        group = (Supply(Aid(hand, pool=65)), *KIT[1:])
        g = self.game("quietSaves", 7312070001, group)
        r = moving.play(g, self.paths["square"])
        self.assertEqual((r["feet"], r["lay"], r["helpedUp"], r["pool"]), (55, 1, 1, 1))
        self.assertTrue(r["nearEnemy"])
        self.assertEqual(g.line.aura[1], 5)
        self.assertGreater(g.turns.links[0][1], 10)
        self.assertEqual(g.line.hp[1], 1)
        self.assertEqual(g.turns.lay[0], 64)

    def test_stable_prevents_a_later_natural_twenty(self):
        group = (Supply(Aid(REF._replace(cls="Fighter"), fighter=13)), *KIT[1:])
        g = self.game("quietSaves", 7312070126, group)
        r = moving.play(g, self.paths["square"])
        self.assertEqual((r["surge"], r["check"]), (1, 1))
        self.assertEqual(g.line.stable, 2)
        self.assertEqual(g.line.hp[1], 0)
        self.assertEqual(g.line.passed[1] + g.line.fails[1], 0)
        h = self.game("quietSaves", 7312070126, group)
        h.play()
        self.assertEqual((h.line.hp[1], h.line.natural), (1, 1))

    def test_bonus_dash_or_extra_action_preserves_spell(self):
        hand = REF._replace(cls="Artificer", slots=(1,))
        kit = (Supply(Aid(hand, fighter=2)), *KIT[1:])
        g = self.game("quietSaves", 7312070001, kit)
        r = moving.play(g, self.paths["square"], cure=5)
        self.assertEqual((r["cure"], r["slots"], r["surge"]), (1, 1, 1))
        self.assertGreater(g.line.hp[1], 0)
        h = self.game("quietSaves", 7312070001, kit)
        s = moving.play(h, self.paths["square"], spent=True, cure=5)
        self.assertEqual((s["moved"], s["slots"], s["surge"]), (0, 0, 0))

    def test_trigger_never_informed_by_later_saves(self):
        g = self.game("quietSaves")
        g.play()
        for label in ("quiet", "quietNoAid", "knownDead"):
            other = self.game(label)
            other.play()
            self.assertEqual(g.arrive.offer, other.arrive.offer)
            self.assertEqual(g.arrive.exposed, other.arrive.exposed)
            self.assertEqual(g.line.before, other.line.before)
        self.assertTrue(g.arrive.personal_prompt)
        self.assertEqual(g.up, 0b1011)  # Guide was stunned before acting.
        self.assertEqual(g.relief.arrows, [19, 0, 20, 19])

    def test_no_fictitious_charges(self):
        g = self.game("quietSaves")
        a = g.play()
        report.check(a, self.plans["quietSaves"], 1)
        for value in ({"lost": 4}, {"bows": 9}, {"delayed": 1}, {"up": 7}):
            with self.assertRaises(ValueError):
                report.check({**a, **value}, self.plans["quietSaves"], 1)

    def test_alliance_threshold_observes_actual_survivor(self):
        self.assertEqual(threshold(7, 0), "refused")
        self.assertEqual(threshold(7, 0, extra=True), "allied")
        self.assertEqual(threshold(3, 4), "allied")
        self.assertEqual(threshold(3, 4, walking=True), "pending")
        self.assertEqual(threshold(3, 0, walking=True), "allied")
        with self.assertRaises(ValueError):
            threshold(4, 4)


class Trace(TestCase):
    def test_source_and_all_receipts(self):
        report.verify()
        audit = json.loads((HERE / "audit.json").read_bytes())
        self.assertIs(audit["rankEligible"], False)
        self.assertEqual(audit["profiles"], 548)
        self.assertEqual(audit["rules"], report.sha(report.PINS.read_bytes()))
        self.assertEqual(len(audit["examples"]), 5)
        for name, stamp in audit["script"].items():
            self.assertEqual(report.sha((report.HERE / name).read_bytes()), stamp, name)
        self.assertTrue(set(audit["batches"]["all"]).isdisjoint(audit["batches"]["fresh"]))
        for name, n, stamp in audit["files"]:
            self.assertEqual(report.sha((HERE / name).read_bytes()), stamp, name)
            reader = gzip.open if name.endswith("gz") else open
            with reader(HERE / name, "rt", encoding="utf-8-sig") as f:
                self.assertEqual(sum(1 for _ in csv.reader(f)) - 1, n, name)
        _, frames, plans, pick = prepare()
        self.assertEqual(report.digest(frames), audit["panels"])
        self.assertEqual(report.digest(plans), audit["movement"])
        self.assertEqual(pick, audit["ruler"])

    def test_values_and_replacements(self):
        for path in ("opening", "aftermath", "approach"):
            with (HERE / (path + "-fresh.csv")).open(encoding="utf-8-sig") as f:
                table = list(csv.DictReader(f))
            self.assertEqual(len({(r["anchor"], r["identity"]) for r in table}), 28)
            for row in table:
                if row["role"] == "replacement":
                    self.assertTrue(
                        all(
                            not value or float(value) == 0
                            for key, value in row.items()
                            if key.endswith("Net")
                        )
                    )
                if path == "aftermath" and row["condition"] == "guideSaves":
                    self.assertEqual(row["more"], "")
        with (HERE / "directions.csv").open(encoding="utf-8-sig") as f:
            n = sum(int(v["opposite-up"]) + int(v["opposite-down"]) for v in csv.DictReader(f))
        with gzip.open(HERE / "opposite.csv.gz", "rt", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                self.assertEqual(int(r["own"]) - int(r["substitute"]), int(r["net"]))
                self.assertLess(int(r["own"]) * int(r["net"]), 0)
                n -= 1
        self.assertEqual(n, 0)
