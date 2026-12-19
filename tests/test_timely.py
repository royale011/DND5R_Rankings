"""Observed turn order, priced recovery and matched-person evidence."""

import csv
import gzip
import json
from collections import Counter
from unittest import TestCase

from test_roles import INFO, card, member

from strength.adventure import grid_policy
from strength.adventure import timely_aid as aid
from strength.adventure import timely_colossus as room
from strength.adventure import timely_cost as cost
from strength.adventure import timely_estimate as estimate
from strength.adventure import timely_follow as follow
from strength.adventure import timely_more as more
from strength.adventure import timely_order as order
from strength.adventure import timely_report as report
from strength.adventure import timely_review as review
from strength.adventure import timely_station as station
from strength.adventure import timely_trials as trials
from strength.adventure.fort_field import Field
from strength.adventure.fort_map import FLOOR
from strength.adventure.fort_units import G
from strength.adventure.live_pilot import sha
from strength.adventure.roles_loadout import Member
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/timely-20261219"


class Observation(TestCase):
    def test_action_during_own_turn(self):
        view = order.Order(2)
        self.assertEqual(view.window(2, ["new"]), "before")
        self.assertEqual(view.window(1, ["new"]), "unknown")
        self.assertEqual(view.window(2, ["new"], crossing=True), "unknown")

    def test_missed_turn_does_not_erase_previously_known_order(self):
        view = order.Order(2)
        for i in (3, 3, "snake", "snake"):
            view.observe(i)
        view.start()
        self.assertEqual(view.window(3, ["snake"]), "before")
        view.observe(3)
        view.start()
        self.assertEqual(view.window(3, ["snake", "reinforcement"]), "unknown")
        self.assertEqual(view.window(3, ["snake"]), "before")
        view.reset()
        self.assertIsNone(view.before(3, "snake"))

    def test_cyclic_and_incomplete_evidence(self):
        view = order.Order(0)
        view.observe(3)
        view.start()
        view.observe("enemy")
        view.start()
        self.assertIsNone(view.before(3, "enemy"))
        view.observe("enemy")
        view.observe(3)
        view.start()
        self.assertEqual(view.window(3, ["unknown", "enemy"]), "late")
        view.observe(3)
        view.observe("enemy")
        with self.assertRaises(ValueError):
            view.start()

    def test_reaction_not_a_turn(self):
        view = order.Order(1)
        view.observe("foe", regular=False, reach=10)
        view.observe(2)
        view.start()
        self.assertEqual(view.ranges, {"foe": 10})
        self.assertIsNone(view.before(2, "foe"))

    def test_public_control_filters_new_actors(self):
        entries = [(-21, 0, "hidden"), (-19, 1, 2), (-12, 1, 3), (-7, 0, "pair"), (-1, 1, 0)]
        v = station.announced(entries, 3, {2, 3, 0, G[1]})
        self.assertFalse(v.before(2, G[1]))
        self.assertTrue(v.before(0, 2))
        self.assertIsNone(v.before(0, "hidden"))
        self.assertIsNone(v.before(0, G[0]))

    def test_no_future_order_in_standard(self):
        g, p, q = field()
        g.tendency = "standard"
        g.witnesses = {p.i: order.Order(p.i)}
        teammate = member("Monk", "Mercy", 2)
        teammate.pos = (-4, -6)
        g.party.append(teammate)
        foe = member("Fighter", i=3)
        foe.pos = (-4, -5)
        foe.i = "snake"
        g.enemy = {"snake": foe}
        p.stock["lay"] = 0
        for posted in ([(-10, 1, 2), (0, 0, "snake")], [(0, 0, "snake"), (10, 1, 2)]):
            g.order = posted
            self.assertEqual(station.assess(g, p, q, g.party)[0], "unknown")
        g.witnesses[0].observe("snake")
        g.witnesses[0].observe(2)
        g.witnesses[0].start()
        self.assertEqual(station.assess(g, p, q, g.party)[0], "late")

    def test_alternative_not_vetoed_by_later_helper(self):
        self.assertEqual(order.choose([("late", 0, 0), ("before", 15, 3)])[2], 3)
        self.assertEqual(order.choose([])[0], "none")
        self.assertTrue(station.leave("standard", True, "late"))
        self.assertTrue(station.leave("standard", True, "unknown"))
        self.assertFalse(station.leave("wait", True, "unknown"))
        self.assertFalse(station.leave("position", True, "late"))
        self.assertFalse(station.leave("standard", False, "before"))
        self.assertTrue(station.leave("standard", True, "dead"))


def field(mode="square", cls=Field):
    g = cls.__new__(cls)
    p = member("Paladin", i=0)
    p.stock["lay"] = 65
    q = member("Fighter", i=1)
    p.pos = (-7, -6)
    q.pos = (-3, -6)
    q.life.harm(q.hp)
    p.main = p.bonus = True
    p.move = 30
    g.party = [p, q]
    g.enemy = {}
    g.mode = mode
    g.logbook = Counter()
    g.owner = 0
    g.force = None
    g.floor = FLOOR
    g.civilians = []
    return g, p, q


class Rescue(TestCase):
    def test_position_must_really_be_reachable(self):
        g, p, q = field()
        p.move = 10
        self.assertIsNone(aid.plan(g, p, q, p, current=True))
        p.move = 15
        self.assertEqual(aid.plan(g, p, q, p, current=True).distance, 15)
        p.pinned = "snake"
        self.assertIsNone(aid.plan(g, p, q, p, current=False))
        q.pos = (-6, -6)
        self.assertEqual(aid.plan(g, p, q, p, current=False).kind, "lay")
        p.stun = ("word", 1, 10)
        self.assertIsNone(aid.plan(g, p, q, p, current=False))

    def test_diagonal_parity_at_the_endpoint(self):
        for mode, price, carry in (("square", 10, 10), ("alternating", 15, 15)):
            g, p, q = field(mode)
            q.pos = (-4, -3)
            route = aid.approach(g, p, q, 5, p, 15, 0)
            self.assertEqual(route[0][1], price)
            self.assertEqual(aid.approach(g, p, q, 5, p, 20, 1)[0][1], carry)
            p.pos = (-6, -5)
            self.assertEqual(aid.approach(g, p, q, 5, p, 10, 1)[0][1], 10 if mode == "alternating" else 5)

    def test_rough_terrain_and_occupied_goal(self):
        g, p, q = field()
        p.pos = (-4, -5)
        q.pos = (-2, -5)
        g.floor = frozenset([p.pos, (-3, -5), q.pos])
        self.assertIsNone(aid.approach(g, p, q, 5, p, 5, 0))
        self.assertEqual(aid.approach(g, p, q, 5, p, 10, 0)[0][1], 10)
        g.civilians = [(-3, -5)]
        self.assertIsNone(aid.approach(g, p, q, 5, p, 30, 0))

    def test_no_walk_through_enemy_and_no_free_approach(self):
        g, p, q = field()
        g.floor = frozenset((x, -6) for x in range(-7, -2))
        attacker = member("Fighter", i=2)
        attacker.pos = (-5, -6)
        attacker.card = None
        g.enemy = {"foe": attacker}
        self.assertIsNone(aid.approach(g, p, q, 5, p, 30, 0))
        g.enemy = {}

        def intercept(c, path):
            c.life.harm(c.hp)

        g.walk = intercept
        self.assertTrue(aid.remedy(g, p, q))
        self.assertEqual((g.logbook["failedApproach"], p.stock["lay"], q.hp), (1, 65, 0))

    def test_consuming_last_slot_on_approach(self):
        g, p, q = field()
        h = Member(0, p.pos, card("Cleric", spells=("Cure Wounds",), slots=(1,)), INFO, "")
        g.party[0] = h
        h.main = True
        h.move = 30

        def intercept(c, path):
            c.pos = path[0][-1]
            c.spent = True

        g.walk = intercept
        self.assertFalse(aid.remedy(g, h, q))
        self.assertEqual(g.logbook["failedApproach"], 1)
        self.assertEqual(q.hp, 0)
        self.assertEqual(aid.plan(g, h, q, h, current=False).kind, "touch")

    def test_actual_focus_and_remaining_movement(self):
        p = member("Monk", "Mercy")
        p.stock["focus"] = 1
        self.assertIn(("hands", 5), aid.methods(p, current=True, main=True, bonus=False))
        p.stock["focus"] = 0
        self.assertFalse(list(aid.methods(p, current=True, main=True, bonus=True)))
        p.speed = 40
        p.life.prone = True
        p.hindered = True
        self.assertEqual(aid.movement(p, False), 18)

    def test_pool_and_real_cost(self):
        g, p, q = field(cls=cost.Invest)
        p.pos = (-4, -6)
        p.stock["lay"] = 17
        g.hero = 0
        g.heal = lambda p, q, n, name: q.life.heal(n)
        self.assertEqual(cost.choice(g, p, q, "third")[-2:], ("lay", 17))
        g.pay_aid(p, q, "lay", 17)
        self.assertEqual((p.bonus, p.main, p.stock["lay"], q.hp), (False, True, 0, 17))

    def test_smaller_purchase_uses_past_damage_only(self):
        self.assertEqual(estimate.buy([(60, 1, 0, "lay", 60), (70, 0, -6, "heal", 6)], 23), ("lay", 23))
        self.assertEqual(estimate.buy([(13, 0, -1, "touch", 1), (24, 1, -4, "word", 4)], 12), ("touch", 1))
        with self.assertRaises(ValueError):
            estimate.buy([], 0)

    def test_interrupted_cast_is_not_an_unused_action(self):
        g, p, q = field(cls=cost.Invest)
        g.hero = 0
        g.cast = lambda *a: -1
        g.pay_aid(p, q, "heal", 6)
        self.assertFalse(p.main)
        self.assertEqual((q.hp, g.logbook["rank"], g.logbook["stoppedHeal"]), (0, 0, 1))

    def test_never_repurpose_the_seventh(self):
        g, p, q = field()
        c = Member(2, p.pos, card("Cleric", spells=("Heal",), slots=(0, 0, 0, 0, 0, 0, 1)), INFO, "")
        c.main = True
        self.assertIsNone(cost.choice(g, c, q, "sixth"))
        self.assertEqual(list(aid.methods(c, current=True, main=True, bonus=False)), [("heal", 60)])


class CostsAndSignals(TestCase):
    def test_later_fall_is_not_a_successful_turn(self):
        result = follow.outcome([["aid", 3, "word", 15], ["hit", "G", 15, 0], ["turn", 0, 0]])
        self.assertEqual(
            (result["fell"], result["woke"], result["active"], result["unavailable"]), (1, 1, 0, 1)
        )
        self.assertEqual(follow.outcome([["depart", 10]])["left"], 1)
        self.assertEqual(follow.outcome([])["closed"], 1)

    def test_no_injury_from_opportunity_alone(self):
        record = review.event_counts(
            {
                "events": [["opportunity", "danger", True], ["patient", 1, 0]],
                "actor": 1,
                "offers": [["late", 0, 2, "lay", ["danger"]]],
                "local": True,
            }
        )
        self.assertEqual(
            [record[k] for k in ("seenThreatTurn", "woundBeforeAid", "raised", "saveDue")], [1, 0, 0, 1]
        )

    def test_prevention_not_retroactive(self):
        g, p, q = field(cls=estimate.Estimate)
        g.witnesses = {p.i: order.Order(p.i)}
        g.observed = {}
        g.tendency = "standard"
        p.pos = (-4, -6)
        self.assertFalse(station.hazards(g, p, q, p))

    def test_reject_duplicated_or_incomplete_evidence(self):
        r = bytearray(review.SIZE)
        r[0] = r[1] = 1
        with self.assertRaises(ValueError):
            review.status(r)
        r[1] = 0
        r[2] = r[4] = r[5] = r[6] = r[7] = r[10] = r[11] = r[12] = 1
        with self.assertRaises(ValueError):
            review.status(r)
        with self.assertRaises(ValueError):
            review.decode(r.hex())

    def test_high_level_payment_needs_a_real_slot(self):
        r = [0] * (review.SIZE + len(cost.COST))
        r[review.SIZE + cost.COST.index("sixth")] = 1
        with self.assertRaises(ValueError):
            more.paid(r)
        for k in ("watch", "high", "heal", "mainPaid"):
            r[review.SIZE + cost.COST.index(k)] = 1
        r[review.SIZE + cost.COST.index("rank")] = 6
        r[3] = 1
        self.assertEqual(more.paid(r)[1]["sixth"], 1)

    def test_all_286_trios_rotated_in_both_samples(self):
        seen = set()
        for dataset in ("old", "new", "whole"):
            cases = trials.cases(dataset)
            self.assertEqual(len(cases), 572)
            self.assertFalse({s for s, _, _ in cases} & seen)
            seen.update(s for s, _, _ in cases)
            for a in (0, 286):
                self.assertEqual(len({tuple(sorted(c)) for _, _, c in cases[a : a + 286]}), 286)

    def test_quarantine_both_measures_when_second_unverified(self):
        def checked(mode, key, r):
            grid_policy.consistent(r, "same-rule geometry")

        pair = {"square": {0: False, 1: True}, "alternating": {0: True, 1: True}}
        self.assertEqual(grid_policy.choose(pair, checked)["primary"], "alternating")
        pair["alternating"][1] = False
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(pair, checked)


class Sentinels(TestCase):
    def test_pickup_requires_contact(self):
        g = room.Gate.__new__(room.Gate)
        p, q = member("Monk"), member("Cleric", i=1)
        g.party = [p, q]
        p.pos = [0, 0, 0]
        q.pos = [15, 0, 0]
        g.holding = 1
        g.mode = "square"
        g.loose = True
        g.stats = Counter()
        g.take(p)
        self.assertTrue(g.loose)
        p.pos = [10, 0, 0]
        g.take(p)
        self.assertEqual((g.holding, p.carry, g.stats["retrieved"]), (0, True, 1))

    def test_failed_save_costs_the_slot_and_cannot_move_party(self):
        g = room.Gate.__new__(room.Gate)
        p = Member(0, [0, 0, 0], card("Wizard", spells=("Teleport",), slots=(0, 0, 0, 0, 0, 0, 1)), INFO, "")
        p.carry = p.main = True
        g.mode = "square"
        g.stats = Counter()
        g.logbook = []
        g.party = [p]
        g.hero = 0
        g.turn = 1
        g.policy = "again"
        g.loose = False
        g.save = lambda *a, **k: False
        self.assertTrue(g.send(p))
        self.assertEqual(
            (g.stats["paid"], g.stats["fizzled"], g.stats["arrived"], p.slots[-1], p.main),
            (1, 1, 0, 0, False),
        )
        self.assertFalse(g.send(p))

    def test_declared_consent_does_not_pick_up_fragment(self):
        g = room.Gate.__new__(room.Gate)
        p = Member(0, [0, 0, 0], card("Wizard", spells=("Teleport",), slots=(0, 0, 0, 0, 0, 0, 1)), INFO, "")
        q = member("Fighter", i=1)
        q.pos = [5, 0, 0]
        q.life.harm(q.hp)
        p.main = True
        p.carry = q.carry = False
        g.mode = "square"
        g.stats = Counter()
        g.logbook = []
        g.party = [p, q]
        g.turn = 1
        g.hero = 0
        g.policy = "agreed"
        g.loose = True
        g.holding = 1
        self.assertFalse(g.send(p))
        g.take(p)
        g.policy = "again"
        self.assertFalse(g.send(p))
        g.policy = "agreed"
        g.save = lambda *a, **k: True
        self.assertTrue(g.send(p))
        self.assertEqual((g.stats["departedDown"], g.stats["arrived"], q.hp), (1, 1, 0))


class Evidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DATA / "audit.json").read_bytes())

    def rows(self, file):
        with (gzip.open if file.endswith(".gz") else open)(DATA / file, "rt", encoding="utf-8-sig") as f:
            yield from csv.DictReader(f)

    def test_no_rating_implicitly_promoted(self):
        self.assertIs(self.audit["score"], False)
        self.assertEqual(self.audit["roster"], 548)
        self.assertEqual(self.audit["plans"], list(trials.TRAITS))
        self.assertEqual(self.audit["fields"], list(trials.FIELDS))
        self.assertEqual(self.audit["checksPerPlan"], 6 * self.audit["rowsPerPlan"] // 572)

    def test_registered_inputs_and_outputs(self):
        spec = report.verify()
        self.assertEqual(len(spec["runs"]), 11)
        self.assertEqual(self.audit["registry"], sha(report.SOURCES.read_bytes()))
        self.assertEqual(
            self.audit["scripts"], {p.name: sha(p.read_bytes()) for p in report.HERE.glob("timely_*.py")}
        )
        for f, n, h in self.audit["files"]:
            self.assertEqual(sha((DATA / f).read_bytes()), h)
            self.assertEqual(sum(1 for _ in self.rows(f)), n)
        for key in ("patients", "decisions"):
            self.assertEqual(sha((DATA / (key + ".json.gz")).read_bytes()), self.audit[key][1])

    def test_real_reports_match_people_and_reference(self):
        n = 0
        for row in self.rows("routes.csv.gz"):
            v = {
                k: int(row[k])
                for k in (
                    "safe",
                    "dead",
                    "unresolved",
                    "cases",
                    "safeNet",
                    "selfSafeNet",
                    "othersSafeNet",
                    "attempt",
                    "home",
                    "interrupted",
                    "joined",
                )
            }
            self.assertEqual(v["safe"] + v["dead"] + v["unresolved"], 4 * v["cases"])
            self.assertEqual(v["cases"], 572)
            self.assertEqual(v["safeNet"], v["selfSafeNet"] + v["othersSafeNet"])
            self.assertEqual(v["attempt"], v["home"] + v["interrupted"])
            self.assertLessEqual(v["joined"] + v["home"], 572)
            n += row["sample"] == "whole"
        self.assertEqual(n, self.audit["rowsPerPlan"] * len(trials.TRAITS) // 572)

    def test_joint_treatment_consumption(self):
        for r in self.rows("combined.csv.gz"):
            self.assertEqual(int(r["high"]), int(r["bonusPaid"]) + int(r["mainPaid"]))
            self.assertEqual(
                int(r["high"]),
                int(r["lay"]) + int(r["stoppedHeal"]) + sum(int(r[x]) for x in cost.COST[9:15]),
            )
            self.assertEqual(int(r["cases"]), 286)

    def test_first_patient_payload(self):
        data = json.loads(gzip.decompress((DATA / "patients.json.gz").read_bytes()))
        self.assertEqual(sum(len(r) for _, r in data), self.audit["patients"][0])
        for _, rows in data:
            for _, _, plan, r, b, a in rows:
                self.assertEqual(r["hp"][r["target"]], 0)
                self.assertTrue(r["hp"][r["actor"]] > 0)
                if plan == "estimate":
                    self.assertTrue(0 < r["need"] <= sum(r["witnessed"].values()) + 1)
                for v in (b, a):
                    outcome = follow.outcome(v)
                    self.assertEqual(sum(outcome[x] for x in ("active", "left", "closed", "unavailable")), 1)

    def test_direct_replay_of_offers_and_hidden_order(self):
        data = json.loads(gzip.decompress((DATA / "decisions.json.gz").read_bytes()))
        self.assertEqual(len(data), self.audit["decisions"][0])
        for case in data:
            review.verify_probe(case["observe"])
            self.assertEqual(set(case["results"]) - {"oldMedical"}, set(station.PLANS))

    def test_price_never_implies_arrival(self):
        for r in self.rows("giant.csv"):
            self.assertEqual(int(r["source"]) + int(r["otherSource"]), int(r["paid"]))
            self.assertEqual(int(r["fizzled"]) + int(r["arrived"]), int(r["paid"]))
            self.assertEqual(int(r["remaining"]) + int(r["stageTurns"]), 9 * int(r["stage"]))

    def test_bard_progression_and_implicit_alternatives(self):
        sources = list(self.rows("loadouts.csv.gz"))
        self.assertEqual(len(sources), 27)
        for tag in ("Bard", "Wizard", "Sorcerer"):
            base = [r for r in sources if r["class"] == tag and r["share"]]
            self.assertEqual(len(base), 8)
            self.assertAlmostEqual(sum(float(r["share"]) for r in base), 1)
            self.assertTrue(all(r["count"] == "17" and int(r["ready"]) == (tag != "Bard") for r in base))
        extra = [r for r in sources if not r["share"]]
        self.assertEqual(sum(r["ready"] == "1" for r in extra), 3)

    def test_same_build_on_replacement_side(self):
        rows = {
            (r["sample"], r["mode"], r["identity"], r["batch"], r["plan"]): r
            for r in self.rows("prepared.csv.gz")
        }
        for (label, m, k, b, p), r in rows.items():
            mate = rows[label, m, "Ref", b, p]
            self.assertEqual(int(r["arrivedNet"]), int(r["arrived"]) - int(mate["arrived"]))
            if p == "ownBard" and k != "Bard":
                self.assertEqual(r["arrived"], rows[label, m, k, b, "original"]["arrived"])
            if p == "allBards" and k != "Bard":
                self.assertEqual(r["arrived"], rows[label, m, k, b, "peers"]["arrived"])

    def test_arrival_hidden_by_alternative_exit(self):
        logs = list(self.rows("return.csv.gz"))
        self.assertEqual({r["sample"] for r in logs}, {"prior", "replication"})
        for r in logs:
            self.assertEqual(int(r["allOut"]), int(r["readyWithin8"]) + int(r["overEight"]))
            self.assertLessEqual(int(r["portal"]), int(r["sevenPaid"]))
            if r["strategy"].endswith("/formed"):
                self.assertEqual(r["portal"], "0")

    def test_refuses_illegal_switch(self):
        from strength.adventure import timely_prepared as spells

        singer = card("Bard")
        other = card("Cleric")
        changed = spells.switch(singer, True)
        self.assertEqual(singer.kit.apply().hand.slots, changed.kit.apply().hand.slots)
        self.assertNotIn("Teleport", singer.kit.apply().hand.spells)
        self.assertIn("Teleport", changed.kit.apply().hand.spells)
        with self.assertRaises(ValueError):
            spells.switch(other, True)
        with self.assertRaises(ValueError):
            spells.switch(changed, True)
