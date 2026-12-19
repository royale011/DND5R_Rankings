"""Party outcomes, eligibility and cost continuity. No test derives a rating."""

import csv
import gzip
import json
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from types import SimpleNamespace
from unittest import TestCase

from strength.adventure import grid_policy
from strength.adventure import roles_actions as actions
from strength.adventure import roles_day as outcome
from strength.adventure import roles_exit as exit_route
from strength.adventure import roles_flight as flight
from strength.adventure import roles_loadout as skills
from strength.adventure import roles_mine as mine
from strength.adventure import roles_report as report
from strength.adventure import roles_rescue as medic
from strength.adventure import roles_trials as study
from strength.adventure.chapter_hands import helpers
from strength.adventure.field_challenges import Check, probability
from strength.adventure.fort_cards import Tool
from strength.adventure.fort_units import G, helper
from strength.adventure.live_pilot import sha
from strength.adventure.militia_hands import Aid
from strength.adventure.relay_profile import Profile, key, recover
from strength.adventure.rescue_targets import Casualty
from strength.storage import ROOT

DIR = ROOT / "docs/work-notes/roles-20261219"


def card(name, form="", spells=(), slots=()):
    template = helper(Aid(helpers()[0]))
    hand = template.kit.origin.aid.hand._replace(cls=name, slots=slots, spells=spells)
    kit = template.kit._replace(origin=template.kit.origin._replace(aid=Aid(hand)))
    return template._replace(
        kit=kit,
        training=((name, 13),),
        school=form,
        stats=(2, 5, 3, 3, 4, 4),
        far=Tool("Longbow", 10, 5, 1, 8, 150, 600),
        dc=17,
    )


INFO = Profile((8,) * 13, 0, 0)


def member(name, form="", i=0):
    return skills.Member(i, (0, 0), card(name, form, (skills.MARK,) if name == "Ranger" else ()), INFO, form)


class Paid(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, _ = study.trials.day.fields()
        cls.paths, _ = exit_route.maps()

    def fight(self, leader, form="", second="Cleric", controller=actions.Road):
        bodies = [member(leader, form), member(second, i=1), member("Druid", i=2), member("Wizard", i=3)]
        game = controller([p.card for p in bodies], 102, "square", self.maps["square"])
        for p in bodies:
            p.pos = game.team[p.i].pos
        game.party[:4] = bodies
        game.team = bodies
        game.rolls()
        game.tick = 1
        game.owner = 0
        return game, bodies[0], bodies[1]

    def test_identity_is_not_a_short_label(self):
        h = card("Fighter", "Champion")
        self.assertEqual(skills.choose("Fighter/Champion/XPHB", h), "Champion")
        self.assertEqual(skills.choose("Fighter/Champion/PHB", h), "")
        with self.assertRaises(ValueError):
            skills.choose("Fighter/Champion/XPHB", h._replace(training=(("Fighter", 2), ("Cleric", 11))))
        self.assertNotEqual(
            study.hand_group(h, {key(h): INFO}, "Champion"), study.hand_group(h, {key(h): INFO}, "")
        )

    def test_five_free_marks_and_no_other_focus_protection(self):
        game, p, _ = self.fight("Ranger")
        self.assertEqual(p.stock["marks"], 5)
        p.focus = (skills.MARK, 1, (G[0],), 99)
        game.roll = lambda *args: 1
        self.assertTrue(game.save(p, 2, 30, "sample", con=True))
        self.assertFalse(game.save(p, 2, 30, "other"))
        p.focus = ("Fly", 3, (), 99)
        self.assertFalse(game.save(p, 2, 30, "sample", con=True))
        game.disable(p, ("dance", 1, 18))
        self.assertIsNone(p.focus)

    def test_inspiration_cannot_stack_or_refund_a_failed_spend(self):
        game, b, p = self.fight("Bard")
        game.party[2].active = game.party[3].active = False
        game.inspire(b)
        self.assertEqual(p.inspired, (0, 601))
        self.assertEqual(b.stock["inspire"], 3)
        b.bonus = True
        game.inspire(b)
        self.assertEqual(b.stock["inspire"], 3)
        game.roll = lambda *args: 1
        self.assertTrue(game.save(p, 0, 1, "pass"))
        self.assertIsNotNone(p.inspired)
        self.assertFalse(game.save(p, 0, 50, "fail"))
        self.assertIsNone(p.inspired)
        game.inspire(b)
        game.tick += 600
        self.assertFalse(game.save(p, 0, 50, "late"))
        self.assertEqual(game.record["power", 0, "inspireSave"], 1)

    def test_cutting_words_and_valor_compete_for_one_reaction(self):
        game, b, p = self.fight("Bard", "Valor")
        q = game.enemy[G[0]]
        p.inspired = (0, 22)
        game.roll = lambda *args: 5
        self.assertEqual(game.contest(q, p, "hit", None, 20, 20, 25, True), 25)
        self.assertTrue(p.react)
        self.assertEqual(game.contest(q, p, "hit", None, 16, 20, 21, True), 16)
        self.assertFalse(p.react)
        self.assertIsNone(p.inspired)
        self.assertEqual(game.contest(q, p, "hit", None, 16, 20, 21, True), 21)
        self.assertTrue(b.react)

    def test_miss_only_no_natural_one_or_infinite_dice(self):
        g, p, _ = self.fight("Fighter", "Battle Master")
        self.assertEqual(p.stock["superiority"], 4)
        g.roll = lambda *args: 8
        q = g.enemy[G[0]]
        for face, hit in [(1, False), (10, True)]:
            self.assertEqual(g.contest(p, q, "hit", p.card.far, face, 20, 11, hit), 11)
        self.assertEqual(p.stock["superiority"], 4)
        self.assertEqual(g.contest(p, q, "hit", p.card.far, 8, 20, 13, False), 21)
        self.assertEqual(p.stock["superiority"], 3)
        p.debit("superiority", 3)
        self.assertEqual(g.contest(p, q, "hit", p.card.far, 8, 20, 13, False), 13)

    def test_heroic_replaces_one_die(self):
        g, p, _ = self.fight("Fighter", "Champion")
        g.turn_start(p)
        g.frame = (p, g.enemy[G[0]], "trial", p.card.close, False)
        g.roll = lambda k, *a: {"trial/hit": 6, "trial/hit/other": 3, "trial/hit/heroic": 4}[k]
        self.assertEqual(g.advantage("trial/hit", True), 6)
        self.assertFalse(p.heroic)
        p.heroic = True
        self.assertEqual(g.advantage("trial/hit", False, True), 4)

    def test_world_tree_grant_does_not_revive_or_stack(self):
        g, p, q = self.fight("Barbarian", "World Tree")
        p.rage = 3
        g.rage_start(p)
        self.assertEqual(p.temp, 13)
        q.temp = 0
        g.party[2].active = g.party[3].active = False
        g.total = lambda *args: 11
        g.turn_start(p)
        self.assertEqual(q.temp, 11)
        g.turn_start(p)
        self.assertEqual(q.temp, 11)
        g.disable(p, ("dance", 1, 18))
        self.assertEqual((p.temp, q.temp), (13, 0))

    def test_one_zealot_reroll_per_rage(self):
        g, p, _ = self.fight("Barbarian", "Zealot")
        p.rage = 3
        g.rage_start(p)
        g.roll = lambda k, *args: 20 if k.endswith("fanatic") else 1
        self.assertTrue(g.save(p, 4, 18, "x"))
        self.assertFalse(g.save(p, 4, 18, "x"))
        p.debit("rage")
        g.rage_start(p)
        self.assertTrue(g.save(p, 4, 18, "x"))

    def test_off_turn_and_wounded_conditions(self):
        g, p, _ = self.fight("Ranger", "Hunter")
        q = g.enemy[G[0]]
        g.total = lambda k, n, *args: n
        self.assertEqual(g.on_hit(p, q, "h", p.card.far, False, 3, 1), 0)
        q.life.hp -= 3
        g.owner = 1
        self.assertEqual(g.on_hit(p, q, "h", p.card.far, True, 3, 1), 2)
        self.assertEqual(g.on_hit(p, q, "h", p.card.far, False, 3, 1), 0)
        self.assertEqual(g.on_hit(p, q, "h", None, False, 3, 1), 0)

    def test_psi_reaction_and_rest_share_one_pool(self):
        g, p, q = self.fight("Fighter", "Psi Warrior")
        g.roll = lambda *args: 6
        self.assertEqual(g.mitigate(q, 18, "slashing", "x"), 9)
        self.assertEqual(g.mitigate(q, 18, "slashing", "y"), 18)
        self.assertEqual(p.stock["psi"], 9)
        p.debit("psi", 3)
        rest = SimpleNamespace(count=Counter(), targets=set())
        recover(rest, p)
        self.assertEqual(p.stock["psi"], 7)
        with self.assertRaises(ValueError):
            recover(rest, p)

    def test_energy_needs_available_reaction(self):
        g, p, _ = self.fight("Monk")
        g.roll = lambda *args: 2
        enemy = g.enemy[G[0]]
        enemy.pos = (p.pos[0], p.pos[1] + 2)
        g.advantage = lambda *args: 17
        hp = p.hp
        g.attack(enemy, p, "hit", 10, 0, 10, 15, "force", melee=True)
        self.assertFalse(p.react)
        self.assertEqual(hp, p.hp)
        g.attack(enemy, p, "hit", 10, 0, 10, 15, "force", melee=True)
        self.assertEqual(hp - 15, p.hp)

    def test_mercy_cost_range_and_release(self):
        g, p, q = self.fight("Monk", "Mercy")
        p.main = True
        q.life.hp = 0
        q.stun = ("dance", 1, 18)
        self.assertTrue(g.aid_one(p, q))
        self.assertTrue(q.awake)
        self.assertFalse(p.main)
        self.assertEqual(p.stock["focus"], 12)

    def chamber(self, index=2, method="portal", slots=(0, 0, 0, 0, 0, 0, 1)):
        crew = [card("Cleric") for _ in range(4)]
        crew[index] = card("Wizard", spells=("Teleport",), slots=slots)
        return flight.Departure(
            crew,
            ("",) * 4,
            {key(c): INFO for c in crew},
            "square",
            123,
            self.paths["square"],
            method=method,
            hero=index,
        )

    def test_no_teleport_through_an_unpaid_or_unseen_seat(self):
        for room in (self.chamber(), self.chamber(0, slots=(1, 1, 1))):
            self.assertFalse(room.move_party())
            self.assertFalse(room.record["transport"])
        room = self.chamber(method="formedPortal")
        self.assertEqual(room.record["shifted"], 1)
        room.save = lambda *args, **kwargs: False
        self.assertFalse(room.move_party())
        self.assertEqual((room.budget, room.party[2].slots[-1]), (8, 0))
        self.assertFalse(room.move_party())
        self.assertEqual(room.budget, 8)

    def test_jump_needs_multiple_reactions(self):
        room = self.chamber()
        for p in room.party:
            p.boot = p.flying = False
        mage = room.party[2]
        mage.available.add("Feather Fall")
        self.assertIsNone(exit_route.feather(room.party))
        with self.assertRaises(ValueError):
            exit_route.ledge(room.party, room.mouth, "square", air=False, rope=True, who=1, loose=False)
        mage.slots = [4]
        mage.slots0 = (4,)
        out, _, jumps, _ = exit_route.ledge(
            room.party, room.mouth, "square", air=False, rope=True, who=1, loose=False
        )
        self.assertEqual((len(out), jumps, len(mage.used)), (4, 4, 4))
        mage.check()

    def test_independent_diagonal_failure_quarantines_whole_batch(self):
        paths = {mode: deepcopy(data[1]) for mode, data in self.paths.items()}
        self.assertEqual(grid_policy.choose(paths, exit_route.audit)["primary"], "square")
        paths["square"]["30"][0]["prices"][1] += 5
        decision = grid_policy.choose(paths, exit_route.audit)
        self.assertEqual(decision["primary"], "alternating")
        self.assertIn("square", decision["quarantined"])
        paths["alternating"]["15"][0]["links"][0] += 5
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(paths, exit_route.audit)

    def test_tax_station_aftercare_owns_the_turn(self):
        g, p, q = self.fight("Monk", "Mercy")
        g.order = [(0, 1, 0), (1, 1, 1), (2, 1, 2), (3, 1, 3), (4, 1, "guard"), (5, 1, "command")]
        g.finished = "cleared"
        q.life.hp = 0
        q.life.failed = 2
        g.roll = lambda *args: 1
        actions.Fort.after_battle(g)
        self.assertTrue(q.awake)
        self.assertEqual(p.stock["focus"], 12)
        self.assertEqual(g.owner, "after")
        self.assertEqual(g.record["postRounds"], 1)

    def test_patient_before_healer_still_has_a_death_save(self):
        g, p, q = self.fight("Monk", "Mercy")
        g.order = [(0, 1, 1), (1, 1, 0), (2, 1, "command"), (3, 1, "guard")]
        g.finished = "cleared"
        q.life.hp = 0
        q.life.failed = 2
        g.roll = lambda *args: 1
        actions.Fort.after_battle(g)
        self.assertTrue(q.life.dead)
        self.assertEqual(p.stock["focus"], 13)

    def test_flurry_has_only_two_strikes_after_treatment(self):
        g, p, q = self.fight("Monk", "Mercy", controller=medic.controllers("flurry")[0])
        p.card = p.card._replace(close=p.card.close._replace(name="Unarmed"))
        p.main = True
        q.life.hp = 0
        enemy = g.enemy[G[0]]
        enemy.pos = p.pos[0], p.pos[1] + 1
        g.advantage = lambda *a, **kw: 1
        self.assertTrue(g.aid_one(p, q))
        self.assertTrue(q.awake and p.main)
        self.assertFalse(p.bonus)
        self.assertEqual(g.record["followUp"], 2)
        self.assertEqual(p.stock["focus"], 12)

    def test_do_not_wait_on_an_unstable_ally(self):
        g, p, q = self.fight("Monk", "Mercy", controller=medic.controllers("steady")[0])
        q.life.hp = 0
        q.life.failed = 2
        g.unplayed = set()
        self.assertFalse(g.reconsider(p, q))
        q.life.stabilize()
        g.unplayed = {q.i}
        self.assertFalse(g.reconsider(p, q))


class Outcome(TestCase):
    def test_stable_under_threat_not_extracted(self):
        bodies = [SimpleNamespace(hp=0, life=Casualty(8, 1, True)) for _ in range(3)]
        for t in bodies:
            t.life.harm(1)
            t.life.stabilize()
        s = SimpleNamespace(men=bodies, finished="incapacitated")
        x = outcome.patrol(s, None, False)
        self.assertEqual((x["road"], x["pending"], x["stopped"]), (0, 7, 7))
        s.finished = "cleared"
        x = outcome.patrol(s, None, False)
        self.assertEqual((x["road"], x["stable"], x["pending"], x["only"]), (7, 7, 0, 1))

    def test_no_second_rescue_or_retroactive_erasure(self):
        people = [SimpleNamespace(hp=4, life=Casualty(6, 4, True)) for i in range(3)]
        s = SimpleNamespace(men=people, finished="cleared")
        t = deepcopy(people[-1])
        t.i = 4
        t.active = True
        t.life.kill("new exposure")
        f = SimpleNamespace(patrol={4: "Ezkaar"}, escorts=[t], station=SimpleNamespace(withdrawn=set()))
        x = outcome.patrol(s, f, True)
        self.assertEqual((x["road"], x["deployed"], x["lost"], x["both"], x["only"]), (7, 4, 4, 1, 0))
        f.escorts.append(t)
        with self.assertRaises(ValueError):
            outcome.patrol(s, f, True)

    def test_inconsistent_outcomes_and_lost_bytes(self):
        row = dict.fromkeys(study.FIELDS, 0)
        row.update(originalDead=7, deadHero=1, dead=1)
        report.validate(study.decode(study.encode(row)), 0)
        for field in ("road", "pending", "stable", "deployed", "joined", "lost"):
            with self.assertRaises(ValueError):
                report.validate(dict(row, **{field: 1}), 0)
        with self.assertRaises(ValueError):
            study.decode(study.encode(row)[:-1])

    def test_social_probability_independent_enumeration(self):
        for bonus in (-1, 0, 3, 5, 9, 13):
            for minimum in (1, 10):
                for die in (0, 6, 8):
                    for advantage in (True, False):
                        check = Check(bonus, minimum, advantage)
                        self.assertEqual(mine.backed(check, advantage, die), probability(check, 14, die))
        with self.assertRaises(ValueError):
            mine.backed(Check(1), False, 10)

    def test_support_and_evidence_only_once(self):
        self.assertTrue(mine.accepted(True, False, True, False))
        self.assertFalse(mine.accepted(False, False, True, True))
        self.assertFalse(mine.accepted(False, True, False, False))
        self.assertTrue(mine.accepted(False, True, False, True))

    def test_speaker_may_not_self_inspire(self):
        from strength.adventure.social_roster import COLUMNS, actor

        def person(bonus):
            return actor([bonus if k in ("Persuasion", "Intimidation") else 0 for k in COLUMNS], ())

        a = (person(10), person(1), person(1), person(1))
        self.assertEqual(mine.speaker(a, (8, 0, 0, 0))[2], 0)
        a = (a[0], person(9), a[2], a[3])
        self.assertEqual(mine.speaker(a, (8, 0, 0, 0)), (1, "Persuasion", 8))

    def test_duplicate_shard_stops(self):
        entry = [["Ref", "replacement", ""], "square", "shaft", 859211]
        with self.assertRaises(ValueError):
            flight.merge([[worker, [[entry, {"bits": 1, "n": 1}]]] for worker in (0, 1)])


class Evidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DIR / "audit.json").read_bytes())

    def rows(self, name):
        with (gzip.open if name.endswith(".gz") else open)(DIR / name, "rt", encoding="utf-8-sig") as fp:
            yield from csv.DictReader(fp)

    def test_audit_and_rule_objects(self):
        q = report.verify()
        self.assertGreaterEqual(len(q["objects"]), 104)
        self.assertFalse(self.audit["eligible"])
        self.assertEqual(self.audit["signatures"], sha(report.SPECS.read_bytes()))
        self.assertEqual(self.audit["fields"], list(study.FIELDS))
        for file, h in self.audit["programs"].items():
            self.assertEqual(sha((report.HERE / file).read_bytes()), h)
        for file, n, h in self.audit["receipts"]:
            self.assertEqual(sha((DIR / file).read_bytes()), h)
            self.assertEqual(sum(1 for _ in self.rows(file)), n)
        self.assertEqual(self.audit["records"], 548 * 2 * 2 * 286)

    def test_opposite_and_coverage(self):
        prior = list(
            csv.DictReader((report.DATA / "history.csv").read_text(encoding="utf-8-sig").splitlines())
        )
        now = list(self.rows("history.csv"))
        self.assertEqual(now[: len(prior)], prior)
        self.assertEqual(
            sum(int(r["opposite-up"]) + int(r["opposite-down"]) for r in now[len(prior) :]),
            sum(1 for _ in self.rows("opposite.csv.gz")),
        )
        for r in self.rows("opposite.csv.gz"):
            self.assertLess((F(r["first"]) + F(r["second"])) * F(r["netChange"]), 0)
        routes = list(self.rows("coverage.csv"))
        self.assertEqual(
            Counter(r["role"] for r in routes), {"base": 28, "subclass": 509, "build": 10, "replacement": 1}
        )
        self.assertEqual(sum(int(r["size"]) > 1 for r in routes), 132)
        self.assertTrue(all(r["complete"] == "no" for r in routes))
        self.assertEqual(
            {r["identity"] for r in routes if r["newActions"]}, set(skills.SUBS) | set(skills.BUILDS)
        )
        linked = {r["identity"] for r in self.rows("features.csv.gz") if r["status"] == "partial-observed"}
        self.assertTrue(set(skills.SUBS) <= linked)

    def test_aftercare_and_no_artificial_score(self):
        for r in self.rows("routes.csv"):
            self.assertEqual(int(r["n"]), 572)
            self.assertEqual(sum(int(r[k]) for k in ("road", "pending", "originalDead")), 1716)
            self.assertEqual(int(r["both"]) + int(r["only"]), int(r["anyRescue"]))
            self.assertEqual(int(r["both"]) + int(r["alone"]), int(r["joined"]))
            self.assertLessEqual(int(r["lost"]) + int(r["returned"]), int(r["deployed"]))
            self.assertNotIn("score", r)

    def test_independent_comparison_and_examples(self):
        examples = json.loads((DIR / "examples.json").read_bytes())
        self.assertEqual([len(examples), sha((DIR / "examples.json").read_bytes())], self.audit["examples"])
        self.assertEqual({r["case"] for r in examples}, {"fewer", "more", "later"})
        for row in examples:
            self.assertEqual(row["without"]["origin"], row["cover"]["origin"])
            self.assertEqual(row["ordinary"]["origin"][row["seat"]], "Ref")
        for r in self.rows("paired.csv.gz"):
            self.assertEqual(int(r["n"]), 286)
            self.assertLessEqual(int(r["roadUp"]) + int(r["roadDown"]), 286)
            self.assertLessEqual(int(r["sameCountChangedIDs"]), 286)

    def test_route_budget_and_rows(self):
        for r in self.rows("passage.csv.gz"):

            def x(q, row=r):
                return int(row[q])

            self.assertEqual(x("transport"), x("portal") + x("teleportFailed"))
            self.assertEqual(x("transport"), x("sevenPaid"))
            self.assertEqual(x("readyWithin8") + x("overEight"), x("returnEligible"))
            self.assertLessEqual(x("allOut") + x("rescuePending"), 286)
            self.assertLessEqual(x("allOut"), x("rodOut"))
            self.assertLessEqual(x("rodOut"), x("collected"))
            if r["plan"] in ("outside", "formedOutside"):
                self.assertEqual(x("lost") + x("gained"), 0)

    def test_mortality_keeps_both_stages(self):
        rows = list(self.rows("mercy.csv"))
        self.assertEqual(len(rows), len(medic.PLANS) * 8 * 2)
        for r in rows:
            self.assertEqual(int(r["n"]), 286)
            self.assertEqual(int(r["other"]), int(r["fallenBefore"]) + int(r["fallenAfter"]))
            self.assertLessEqual(int(r["extraHits"]), 2 * int(r["aidBA"]))
        for r in self.rows("exposure.csv"):
            self.assertEqual(int(r["more"]) - int(r["fewer"]), int(r["prior"]) + int(r["later"]))
            self.assertLessEqual(int(r["fromThreat"]), int(r["more"]))
