"""Legality, continuity and paired projections for the level-13 campaign screen."""

import csv
import gzip
import json
from collections import Counter
from pathlib import Path
from unittest import TestCase

from strength.adventure import relay_march as march
from strength.adventure import relay_profile as profile
from strength.adventure import relay_repeat as repeat
from strength.adventure import relay_report as report
from strength.adventure import relay_trials as trials
from strength.adventure import watch_day as day
from strength.adventure.chapter_hands import helpers
from strength.adventure.fort_units import Body, G, helper
from strength.adventure.live_pilot import sha
from strength.adventure.militia_hands import Aid
from strength.adventure.relay_rescue import Moment, Rescue
from strength.adventure.relay_station import Station
from strength.adventure.relay_stock import STOCK, Provision, Satchels
from strength.adventure.relay_traits import Road
from strength.adventure.watch_signal import observe
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/relay-20261219"


class Custody(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, _ = day.fields()
        cls.guard, cls.archer = (helper(Aid(h)) for h in helpers())

    def cleric(self, name="Cleric", *, prepared=True, slots=(4, 3, 3, 3, 2, 1, 1)):
        ref = self.guard
        hand = ref.kit.origin.aid.hand._replace(
            cls=name, slots=slots, spells=("Revivify",) if prepared else ()
        )
        kit = ref.kit._replace(origin=ref.kit.origin._replace(aid=Aid(hand)))
        return ref._replace(kit=kit, training=((name, 13),), dc=18)

    def rescue(self, rule="ordinary", crew=None):
        base = crew or (self.cleric(), self.guard, self.guard, self.archer)
        r = Rescue(base, 112, "square", self.maps["square"])
        r.rolls()
        r.tick = 4
        r.finished = "cleared"
        for e in r.enemy.values():
            e.life.kill("end")
        r.now = Moment(4, 2)
        r.rescue()
        b = r.branch(STOCK[rule])
        for q in b.party:
            q.main = True
        return b

    def death(self, g, who=1, order=1):
        q = g.party[who]
        q.life.kill("failed")
        g.fallen[who] = Moment(g.tick, order)
        return q

    def test_deadline_uses_actor_order(self):
        start = Moment(2, 5)
        self.assertTrue(start.timely(Moment(11, 9)))
        self.assertTrue(start.timely(Moment(12, 4)))
        self.assertFalse(start.timely(Moment(12, 5)))
        self.assertFalse(start.timely(Moment(12, 6)))
        with self.assertRaises(ValueError):
            start.timely(Moment(2, 4))

    def test_no_diamond_from_an_unsold_gem_or_an_empty_market(self):
        people = self.rescue().team
        for sale, market, expected in (
            (False, False, 0),
            (True, False, 0),
            (False, True, 0),
            (True, True, 1),
        ):
            store = Satchels(people, Provision(sold_topaz=sale, diamond_available=market))
            self.assertEqual(sum(store.gems), expected)
            self.assertEqual(store.cost, expected * 300)
        for n, m in ((0, 2), (8, 9), (7, 0)):
            with self.assertRaises(ValueError):
                Provision(n, m)

    def test_revive_spends_diamond_or_one_intervention(self):
        for plan, divine, rank in (("ordinary", 0, 0), ("gem", 1, 3)):
            g = self.rescue(
                plan,
                (self.cleric(), self.cleric("Fighter", prepared=False, slots=()), self.guard, self.archer),
            )
            actor = g.team[0]
            body = self.death(g)
            self.assertFalse(g.sight(actor, body))
            self.assertTrue(g.restore(actor, body))
            self.assertEqual(body.hp, 1)
            self.assertTrue(body.life.prone)
            self.assertFalse(g.restore(actor, body))
            self.assertEqual(actor.divine, divine)
            self.assertEqual(sum(g.goods.gems), 0)
            self.assertEqual(g.actions[-1][5], rank)
            self.assertEqual(len(actor.used), int(bool(rank)))
            self.assertFalse(actor.main)
            d = march.depart(g)
            _, care = march.assemble(g, d, 18, "prayer")
            self.assertEqual(care.count["prayer"], divine)

    def test_decline_distance_component_and_slot(self):
        for rule in ("refuse", "ordinary", "gem"):
            g = self.rescue(rule)
            body = self.death(g)
            p = g.team[0]
            if rule == "ordinary":
                p.pos = (1, 70)
            if rule == "gem":
                p.divine = 0
                p.spent = True
            self.assertFalse(g.restore(p, body))
            self.assertTrue(body.life.dead)
            self.assertFalse(p.used)
            self.assertEqual(sum(g.goods.gems), int(rule == "gem"))
        g = self.rescue("gem")
        p = g.team[0]
        p.divine = 0
        p.available.clear()
        self.assertFalse(g.restore(p, self.death(g)))
        self.assertEqual(sum(g.goods.gems), 1)

    def test_raise_dead_has_real_ordeal(self):
        g = self.rescue("gem")
        q = self.death(g)
        init = q.init
        old = q.aid.hand.entry.seat.actor["Medicine"].modifier
        before = q.saves
        g.now = Moment(14, 2)
        self.assertTrue(g.restore(g.team[0], q))
        self.assertEqual(g.review["Raise Dead"], 1)
        self.assertEqual(sum(g.goods.gems), 1)
        self.assertEqual(q.init, init - 4)
        self.assertEqual(q.saves, tuple(v - 4 for v in before))
        self.assertEqual(q.aid.hand.entry.seat.actor["Medicine"].modifier, old - 4)
        q.life.harm(1)
        q.life.death_save(13)
        self.assertEqual(q.life.failed, 1)
        q.life.death_save(20)
        self.assertEqual(q.hp, 1)

    def test_militia_cannot_take_supplies_after_silent_wipe(self):
        g = self.rescue("shared")
        for q in g.team:
            q.life.harm(q.hp)
            q.life.stabilize()
        p = g.men[0]
        p.pos = (-2, 64)
        self.assertFalse(g.dose(p, g.team[0]))
        self.assertEqual(sum(g.goods.bottles), 8)
        g.team[2].life.heal(1)
        g.call(g.team[2])
        self.assertTrue(g.dose(p, g.team[0]))
        self.assertTrue(p.handled)
        self.assertFalse(p.bonus)
        self.assertFalse(g.dose(p, g.team[1]))
        self.assertEqual(sum(g.goods.bottles), 7)
        self.assertEqual(g.review["patrolDose"], 1)
        self.assertEqual(g.review["dose"], 1)
        g.goods.check()

    def test_no_overlap_and_no_false_four(self):
        g = self.rescue()
        for p in g.men[1:]:
            p.life.kill("failed")
        g.men[0].life.harm(g.men[0].hp)
        g.men[0].life.stabilize()
        d = march.depart(g)
        self.assertTrue(d.ready)
        self.assertEqual(len(d.walking), 3)
        self.assertFalse(set(d.walking) & set(d.reserved))
        self.assertEqual(march.depart(g, split=False).state, "split")
        self.assertNotIn(d.courier, d.reserved)

    def test_watch_and_transfer(self):
        g = self.rescue()
        self.death(g, 0)
        d = march.depart(g)
        self.assertEqual((len(d.walking), d.handoff), (3, 1))
        self.assertTrue(d.rounds > 0)
        self.assertEqual(len(d.reserved), 1)
        self.assertFalse(set(d.patrol) & set(d.reserved))
        self.assertNotEqual(d.courier, 0)
        crew, care = march.assemble(g, d, 104, "prayer")
        self.assertFalse(crew[0].active)
        self.assertFalse(care.count["prayer"])
        self.assertFalse(crew[0].awake)

    def test_no_metabolism_or_attack_from_watch(self):
        g = self.rescue(crew=(self.guard, self.guard, self.cleric("Monk"), self.guard))
        m = g.team[2]
        m.stock["focus"] = 5
        m.life.hp = 1
        d = march.Departure((0, 1, 3), (2,), (), 0, 0, 1, "march")
        actors, _ = march.assemble(g, d, 1, "urgent")
        team = tuple(q.card for q in g.team)
        f = Station(team, 1, "square", self.maps["square"], observe(2, "hill"), metabolism=True)
        f.party = actors
        f.attach(g, d, "cover", "expired")
        f.rolls()
        self.assertEqual(f.party[2].stock["focus"], 5)
        self.assertEqual(f.party[2].hp, 1)
        self.assertNotIn(2, [k for _, _, k in f.order])
        self.assertFalse(f.party[2].tiles)
        self.assertFalse(f.party[2].active)

    def test_pact_is_only_recharged_once(self):
        card = self.cleric("Bard", prepared=False, slots=(4, 3, 3, 3, 2, 1))
        card = card._replace(training=(("Bard", 11), ("Warlock", 2)), spells=("Healing Word",))
        p = profile.Adventurer(0, (0, 0), card, profile.Profile((8,) * 13, 1, 2))
        self.assertEqual(p.slots[0], 6)
        for _ in range(3):
            p.spent = False
            self.assertEqual(p.pay("Healing Word", 1), 1)
        self.assertEqual(p.pact_left, 0)
        priest = Body(1, (1, 0), self.cleric())
        priest.divine = 1
        r = march.Rest([priest, p], 232)
        r.prayer(priest)
        self.assertEqual(p.slots[0], 5)
        self.assertEqual(p.refilled, [1, 1])
        self.assertEqual(p.pact_left, 2)
        p.check()
        with self.assertRaises(ValueError):
            r.rest(p)

    def test_half_health_switch_and_spent_action(self):
        g = self.rescue()
        crew = tuple(q.card for q in g.team)
        d = march.depart(g)
        f = Station(crew, 44, "square", self.maps["square"], observe(55, "hill"))
        f.attach(g, d, "cover", "expired")
        h = f.escorts[0]
        h.life.hp = h.life.maximum // 2
        h.held[G[0]] = 15
        f.roll = lambda event, n=20: 20
        f.rear(h)
        self.assertEqual(f.record["escape"], 1)
        self.assertEqual(f.record["wounded"], 1)
        self.assertIn(h.i, f.leaving)
        self.assertEqual(f.record["departed"], 0)
        self.assertEqual(f.record["shot"], 0)

    def test_critical_sneak_vs_first_round_flat(self):
        g = Road((self.cleric("Rogue"), self.guard, self.guard, self.guard), 5, "square", self.maps["square"])
        r = g.team[0]
        r.probe = "assassinate"
        g.rolls()
        g.tick = 1
        g.owner = 0
        r.sneak = True
        target = g.enemy[G[0]]
        before = target.hp
        g.frame = (r, target, "sample", r.card.close, False)
        g.damage(target, 12, "sample", "piercing", critical=True)
        self.assertEqual(before - target.hp, 25)
        self.assertEqual(g.record["openingHit"], 1)

    def test_frenzy_once_per_own_turn(self):
        g = Road(
            (self.cleric("Barbarian"), self.guard, self.guard, self.guard), 5, "square", self.maps["square"]
        )
        r = g.team[0]
        r.probe = "frenzy"
        g.rolls()
        g.tick = 1
        g.owner = 0
        r.rage = 2
        r.advantage = True
        target = g.enemy[G[0]]
        g.frame = (r, target, "edge", r.card.close._replace(name="Greataxe"), False)
        g.total = lambda k, n, f: n
        g.damage(target, 10, "edge", "slashing", critical=True)
        g.damage(target, 10, "edge", "slashing")
        g.tick = 2
        g.owner = 1
        g.damage(target, 10, "edge", "slashing")
        self.assertEqual(g.record["frenzy"], 1)
        self.assertEqual(g.record["bonus"], 6)


class Receipts(TestCase):
    @staticmethod
    def table(file):
        op = gzip.open if file.endswith(".gz") else open
        with op(DATA / file, "rt", encoding="utf-8-sig") as h:
            return list(csv.DictReader(h))

    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DATA / "audit.json").read_bytes())

    def test_every_career_and_phase(self):
        self.assertFalse(self.audit["eligible"])
        self.assertEqual(self.audit["selection"], day.fields()[1])
        self.assertEqual(self.audit["sources"], sha(report.PINS.read_bytes()))
        self.assertEqual(self.audit["health"], profile.SIGNATURE)
        self.assertEqual(report.verify()["count"], 57)
        for filename, checksum in self.audit["programs"].items():
            self.assertEqual(sha((report.HERE / filename).read_bytes()), checksum, filename)
        for name, num, h in self.audit["receipts"]:
            self.assertEqual(sha((DATA / name).read_bytes()), h, name)
            self.assertEqual(len(self.table(name)), num, name)
        self.assertEqual(self.audit["full"]["participants"], 548 * 2 * 2 * 286)

    def test_every_seed_and_position(self):
        for group in trials.SETS:
            for b in trials.SETS[group]:
                cases = [(order, trio) for seed, order, trio in trials.schedule(group) if seed // 10000 == b]
                self.assertEqual(len(cases), 286)
                self.assertEqual({t for o, t in cases}, set(trials.teams.TRIOS))
        for b in repeat.BATCHES:
            schedule = list(repeat.schedule(b))
            self.assertEqual(len(schedule), 286)
            for i in range(13, 287, 13):
                self.assertEqual(
                    set(Counter(t for _, _, trio in schedule[:i] for t in trio).values()), {3 * i // 13}
                )
        with self.assertRaises(ValueError):
            report.independent([], ("square", "alternating"), {})

    def test_reserves_and_rare_seeds(self):
        rows = [r for r in self.table("routes.csv") if r["mode"] == "square" and r["role"] != "replacement"]
        self.assertEqual(Counter(r["role"] for r in rows), {"base": 28, "subclass": 509, "build": 10})
        self.assertEqual(sum(int(r["joined"]) == 0 for r in rows), 139)
        self.assertEqual(sum(int(r["joined"]) == 1 for r in rows), 245)
        openings = [r for r in self.table("openings.csv") if r["mode"] == "square"]
        self.assertEqual(len(openings), 572)
        self.assertEqual(max(int(r["joined"]) for r in openings), 362)
        self.assertEqual(sum(int(r["joined"]) for r in openings), sum(int(r["joined"]) for r in rows))
        self.assertTrue(all(int(r["joinedNet"]) == int(r["joined"]) - int(r["joinedRef"]) for r in rows))
        for r in self.table("ledger.csv.gz"):
            for ev in ("trail", "continued", "court", "roof", "joined", "fighterDead"):
                self.assertEqual(int(r[ev + "Bits"]).bit_count(), int(r[ev]))

    def test_flight_branch_does_not_change_arrival(self):
        for r in self.table("air.csv"):
            self.assertLessEqual(int(r["earlyWin"]), int(r["early"]))
            for k in ("knight", "mage"):
                self.assertLessEqual(int(r[k + "Landed"]), int(r["early"]))
                self.assertEqual(int(r[k]) - int(r["expired"]), int(r[k + "Gains"]) - int(r[k + "Losses"]))
                self.assertLessEqual(int(r["every"]), int(r[k]))
                self.assertLessEqual(int(r[k]), int(r["any"]))
        self.assertEqual(len(self.table("arrivals.csv.gz")), 1096)

    def test_safety_and_noncommuting_motion(self):
        for r in self.table("progress.csv"):
            self.assertEqual(int(r["four"]) + int(r["partial"]), int(r["continued"]))
            self.assertEqual(int(r["roadDeath"]) + int(r["newDeaths"]), int(r["casualties"]))
            self.assertLessEqual(int(r["patrolLoss"]) + int(r["departed"]), int(r["deployed"]))
            if r["condition"] == "direct":
                self.assertEqual(int(r["partial"]), 0)
        old = self.table("history.csv")
        with report.HISTORY.open(encoding="utf-8-sig") as f:
            prior = list(csv.DictReader(f))
        self.assertEqual(old[: len(prior)], prior)
        for r in old[len(prior) :]:
            self.assertEqual(sum(int(r[h]) for h in report.LABELS), int(r["n"]))

    def test_hero_is_not_assumed_to_march(self):
        from strength.adventure import relay_examples

        data = json.loads((DATA / "examples.json").read_bytes())
        self.assertEqual(data["program"], sha(Path(relay_examples.__file__).read_bytes()))
        self.assertFalse(data["eligible"])
        examples = {(r["seed"], r["label"], r["arm"]): r for r in data["examples"]}
        old = examples[7627130157, "Bard", "ordinary"]
        self.assertEqual(old["departure"]["reserved"], [0])
        self.assertEqual(old["departure"]["courier"], 1)
        self.assertEqual(old["stats"]["mobilized"], 3)
        self.assertEqual(examples[7627130157, "Bard", "direct"]["stats"]["continued"], 0)
        for r in examples.values():
            duty = r.get("departure")
            if duty and duty["state"] == "march":
                self.assertIn(duty["courier"], duty["walking"])
                self.assertFalse((set(duty["walking"]) | set(duty["patrol"])) & set(duty["reserved"]))
            if "resources" in r:
                s = r["resources"]
                self.assertEqual(sum(map(sum, s["before"])) - sum(map(sum, s["end"])), len(s["paid"]))
        simply = examples[7627130015, "Cleric", "ordinary"]["stats"]
        bought = examples[7627130015, "Cleric", "diamond"]["stats"]
        self.assertEqual((simply["divine"], simply["prayer"]), (1, 0))
        self.assertEqual((bought["diamond"], bought["prayer"]), (1, 1))
        delayed = examples[7627130176, "Cleric", "ordinary"]
        prompt = examples[7627130176, "Cleric", "diamond"]
        self.assertEqual(delayed["stats"]["Raise Dead"], 1)
        self.assertTrue(delayed["after"][0]["strained"])
        self.assertEqual(prompt["stats"]["Revivify"], 1)
        self.assertFalse(prompt["after"][0]["strained"])
