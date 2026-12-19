"""Return forecasts, shared movement, matching, and checks on conditional counts."""

import csv
import gzip
import json
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from unittest import TestCase
from unittest.mock import patch

from test_roles import INFO, card

from strength.adventure import egress_field as field
from strength.adventure import egress_plan as plan
from strength.adventure import egress_report as report
from strength.adventure import egress_tactics as tactics
from strength.adventure.egress_trials import Run
from strength.adventure.grid_policy import RangeConflict
from strength.adventure.live_pilot import sha
from strength.adventure.relay_profile import key

NORMAL = plan.Kit(30, False, False, False, True, False, True, False, 1, False)


class Budget(TestCase):
    def test_stand_and_climb(self):
        self.assertEqual(plan.rise_price(NORMAL, 70), 40)
        self.assertEqual(plan.rise_price(replace(NORMAL, prone=True), 70), 55)
        self.assertEqual(plan.rise_price(replace(NORMAL, speed=40, climb=True), 70), 25)
        self.assertEqual(plan.rise_price(NORMAL, 80), 15)
        self.assertEqual(plan.stair(NORMAL, 80), 25)

    def test_no_double_action_after_dash(self):
        touch = replace(NORMAL, quick=False, action=True)
        self.assertFalse(plan.forecast(touch, 70, 0, 9, line=True).now)
        self.assertFalse(plan.forecast(NORMAL, 70, 0, 9, line=True).protected)
        self.assertTrue(plan.forecast(NORMAL, 80, 0, 9, line=True).protected)
        self.assertFalse(plan.forecast(touch, 80, 0, 9, line=True).protected)

    def test_no_double_spending(self):
        a = replace(NORMAL, feather=True)
        self.assertFalse(plan.forecast(a, 80, 0, 8, line=False).feather_after)
        self.assertTrue(plan.forecast(replace(a, free_quick=True), 80, 0, 8, line=False).feather_after)
        self.assertTrue(plan.forecast(replace(a, spell_slots=2), 80, 0, 8, line=False).feather_after)

    def test_expired_window(self):
        x = plan.forecast(NORMAL, 70, 0, 2, line=True)
        self.assertLess(x.slack, 0)
        self.assertEqual(plan.decide(x, urgent=True, policy="regular"), "return")
        with self.assertRaises(ValueError):
            plan.forecast(NORMAL, 70, 5, 0, line=True)
        self.assertFalse(hasattr(x, "initiative"))

    def test_return_next_turn_also_counts(self):
        x = plan.forecast(NORMAL, 70, 0, 8, line=True)
        self.assertTrue(x.now and not x.protected)
        self.assertEqual(plan.decide(x, urgent=True, policy="regular"), "go")
        self.assertEqual(plan.decide(x, urgent=True, policy="limit"), "return")
        hurt = replace(x, marginal=True)
        self.assertEqual(plan.decide(hurt, urgent=False, policy="regular"), "return")
        self.assertEqual(plan.decide(hurt, urgent=True, policy="regular"), "go")

    def test_cannot_bank_half_a_step(self):
        self.assertEqual(plan.turns([10] * 6, 15, False, first=5), 2)
        self.assertEqual(plan.turns([10] * 6, 15, False, first=30), 1)
        self.assertEqual(sum(plan.down_prices(NORMAL, 0)), 230)
        self.assertEqual(sum(plan.down_prices(NORMAL, 5)), 240)

    def test_no_enemy_dice(self):
        opts = {
            "healed": True,
            "healthy": True,
            "room": True,
            "rope": True,
            "fall": False,
            "threat": True,
            "screen": False,
            "slots": False,
        }
        self.assertTrue(tactics.choose("balance", **opts))
        self.assertFalse(tactics.choose("balance", **(opts | {"healthy": False})))
        self.assertFalse(tactics.choose("balance", **(opts | {"rope": False})))
        self.assertFalse(tactics.choose("screen", **opts))


class Contact(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.maps, cls.rulers = field.boards()

    def setUp(self):
        team = tuple(
            card(
                name,
                spells=("Cure Wounds", "Shield", "Feather Fall") if i == 1 else (),
                slots=(3, 1) if i == 1 else (),
            )
            for i, name in enumerate(("Fighter", "Cleric", "Wizard", "Rogue"))
        )
        g = Run(team, {key(h): INFO for h in team}, "square", 721, self.maps["square"], 0, "ordinary")
        self.g = g
        self.p = g.party[1]
        self.q = g.party[0]
        for actor in g.party[2:]:
            actor.active = False
        g.ready_below = True
        g.lead = 0
        g.observer = 1
        g.turn = g.tick = g.rng.round = 1
        g.owner = g.line = 1
        g.knot = g.holding_line = True
        g.exit = Counter()
        g.track = Counter()
        g.diary = []
        g.events = []
        g.reactions = set()
        g.holding = 0
        g.loose = False
        g.shaft = list(g.shaft)
        g.steps.update(mouth=1, engine=1, acquired=1)
        self.p.speed = 30
        self.p.pos = [5, 5, 70]
        self.p.main = True
        self.p.reset()
        g.rule_set = field.Policy(80, "safe", "regular")

    def test_vertical_lane_versus_floor(self):
        self.p.pos = [5, 0, 70]
        self.assertFalse(self.g.sight(self.p, self.q, 60))
        self.q.pos = [0, 0, 85]
        self.assertTrue(self.g.sight(self.p, self.q, 60))
        self.p.pos = [5, 0, 0]
        self.assertFalse(self.g.sight(self.p, self.q, 60))

    def test_open_edge_works_both_ways(self):
        self.p.pos = [5, 0, 80]
        self.assertFalse(self.g.sight(self.p, self.q, 60))
        self.g.rule_set = replace(self.g.rule_set, exposed=True)
        self.assertTrue(self.g.sight(self.p, self.q, 60))
        self.assertTrue(self.g.sight(self.q, self.p, 10))
        self.assertTrue(any(self.g.sight(g, self.p, 10) for g in self.g.guards))
        self.p.pos = [5, 0, 70]
        self.assertFalse(self.g.sight(self.p, self.q, 60))

    def test_no_picking_up_through_cover(self):
        self.p.pos = [5, 0, 80]
        self.g.dropped = (0, 5, 85)
        self.g.loose = True
        self.g.take(self.p)
        self.assertTrue(self.g.loose)
        self.g.dropped = (5, 0, 85)
        self.g.take(self.p)
        self.assertTrue(self.p.carry)

    def test_dodge_is_replaced_by_disengage(self):
        p = self.p
        p.pos = self.g.shaft[p.i]["start"]
        p.main = False
        p.dodge = True
        self.g.leave_floor(p, 15)
        self.assertFalse(p.dodge or p.main)
        self.assertEqual(p.pos[2], 80)
        self.assertEqual(self.g.exit["disengage"], 1)
        self.assertEqual(self.g.exit["opportunity"], 0)

    def test_do_not_skip_rising(self):
        self.p.life.prone = True
        self.g.alarm = 2
        with patch.object(self.g, "roll", return_value=20):
            self.g.stage(self.p, 80)
        self.assertEqual(self.p.pos, [5, 0, 80])
        self.assertFalse(self.p.main or self.p.life.prone or self.p.dodge)

    def test_no_free_repeat(self):
        self.g.alarm = 2
        self.g.line = None
        with patch.object(self.g, "roll", return_value=1) as test:
            self.g.stage(self.p, 80)
        test.assert_called_once()
        self.assertEqual(self.p.pos, [5, 5, 70])
        self.assertFalse(self.g.perch)
        self.assertEqual(self.g.exit["failedStage"], 1)

    def test_no_unpaid_disengage(self):
        self.p.pos = self.g.shaft[self.p.i]["start"]
        self.p.main = False
        self.g.leave_floor(self.p, 40)
        self.assertEqual(self.p.pos[2], 85)
        self.assertEqual(self.g.exit["noAction"], 1)

    def test_one_attack_per_guard(self):
        self.p.pos = self.g.shaft[self.p.i]["start"]
        self.p.spent = True
        with patch.object(self.g, "advantage", return_value=1):
            self.g.opportunity(self.p, [5, 0, 85])
            self.assertEqual(self.g.exit["opportunity"], 2)
            self.g.opportunity(self.p, [5, 0, 85])
            self.assertEqual(self.g.exit["opportunity"], 2)
        self.assertFalse(self.p.used)

    def test_unconscious_on_wall_triggers_fall(self):
        g, p = self.g, self.p
        g.rule_set = replace(g.rule_set, exposed=True)
        p.pos = [5, 0, 80]
        p.life.harm(p.hp)
        g.fall(p)
        self.assertEqual(g.exit["fell"], 1)
        self.assertEqual(p.pos[2], 0)
        self.assertEqual(p.life.failed, 1)

    def test_wrong_comparison_is_not_a_fallback(self):
        self.assertEqual(self.rulers["primary"], "square")
        check = field.audit

        def broken(m, k, v):
            if m == "square":
                raise RangeConflict("price")
            check(m, k, v)

        with patch.object(field, "audit", broken):
            maps, decision = field.boards()
            self.assertEqual(list(maps), ["alternating"])
            self.assertEqual(decision["primary"], "alternating")
        with patch.object(field, "audit", side_effect=RangeConflict("bad")), self.assertRaises(RangeConflict):
            field.boards()


D = report.ROOT / "docs/work-notes/egress-20261219"


def rows(tag, d=D):
    p = d / (tag + ".csv")
    with (
        p.open(encoding="utf-8-sig")
        if p.exists()
        else gzip.open(d / (tag + ".csv.gz"), "rt", encoding="utf-8-sig")
    ) as f:
        return list(csv.DictReader(f))


class Record(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((D / "audit.json").read_bytes())
        cls.order = json.loads((D / "order/audit.json").read_bytes())

    def test_signed_replays(self):
        from strength.adventure.chain_catalog import read
        from strength.adventure.landro_order import ORDER_RULE
        from strength.adventure.validation import digest

        report.verify()
        self.assertEqual(self.audit["prior"], sha(report.PINS.read_bytes()))
        self.assertFalse(self.audit["formal"] or self.audit["weightsChanged"] or self.order["formal"])
        self.assertEqual(
            self.audit["code"], {p.name: sha(p.read_bytes()) for p in report.HERE.glob("egress_*.py")}
        )
        self.assertEqual(self.order["initiative"], digest(read("book/book-xdmg.json", ORDER_RULE)))
        self.assertEqual(self.order["prior"], sha((D / "audit.json").read_bytes()))
        for f, h in self.order["code"].items():
            self.assertEqual(sha((report.HERE / f).read_bytes()), h)
        self.assertEqual(self.audit["maps"], {"primary": "square", "quarantined": {}})

    def test_signed_products(self):
        for root, record in ((D, self.audit), (D / "order", self.order)):
            for f, n, h in record["files"]:
                p = root / f
                self.assertEqual(sha(p.read_bytes()), h)
                self.assertEqual(len(rows(f.split(".")[0], root)), n)

    def test_no_lookahead(self):
        from strength.adventure.landro_order import next_actor, tactical

        self.assertTrue(next_actor((0, "defenders", 2, 1), 1, 0))
        self.assertFalse(next_actor((1, 2, "defenders", 0), 1, 0))
        for rule in ("public", "route", "publicWall"):
            self.assertEqual(tactical(rule, public=None, route=True), "spare")
            self.assertEqual(tactical(rule, public=False, route=True), "spare")
            self.assertEqual(tactical(rule, public=True, route=True), "treated")
        with self.assertRaises(ValueError):
            next_actor((0, 1, 2), 1, 0)

    def test_same_action_before_intervention(self):
        from strength.adventure.landro_order import MEASURES, TESTS

        traces = {}
        for r in rows("turns", D / "order"):
            key = tuple(r[k] for k in ("seed", "grid", "plan", "cue", "path"))
            initial = tuple(
                r[k]
                for k in (
                    "first",
                    "patient",
                    "helper",
                    "turn",
                    "patientHP",
                    "helperHP",
                    "prone",
                    "remaining",
                    "lip",
                )
            )
            status = traces.setdefault(key, {})
            self.assertNotIn(r["rule"], status)
            status[r["rule"]] = (initial, tuple(r[k] for k in MEASURES))
            self.assertLessEqual(int(r["gave"]), int(r["attemptHold"]))
        self.assertEqual(len(traces), self.order["count"])
        for v in traces.values():
            self.assertEqual(set(v), set(TESTS))
            self.assertEqual(len({r[0] for r in v.values()}), 1)
            first = int(v["public"][0][0])
            self.assertEqual(v["public"], v["treated"] if first else v["spare"])
            if not first:
                self.assertEqual(v["publicWall"], v["spare"])

    def test_illness_separate_and_turn_preserved(self):
        total = 0
        for r in rows("firstAid"):
            if r["policy"] == "spare" and r["status"] == "all":
                total += int(r["n"])
            self.assertEqual(r["justHealed"], r["n"])
            self.assertLessEqual(int(r["sameTurn"]), int(r["n"]))
            self.assertLessEqual(int(r["bothOut"]), min(int(r["buddySafe"]), int(r["leadSafe"])))
            self.assertEqual(r["cue"] in ("distress", "quietCall"), True)
        self.assertEqual(self.order["count"], total)

    def test_all_unposted_and_helped_people_stay_in_denominator(self):
        people = Counter()
        for r in rows("same"):
            self.assertIn(r["cue"], ("distress", "quietCall"))
            people[r["policy"], r["cue"]] += int(r["n"])
            self.assertTrue(
                0 <= int(r["postBoth"]) <= int(r["returnedAfterAid"]) <= int(r["treated"]) <= int(r["n"])
            )
            self.assertTrue(int(r["leadLost"]) + int(r["leadSafe"]) <= int(r["n"]))
            self.assertTrue(int(r["buddyLost"]) + int(r["buddySafe"]) <= int(r["n"]))
            self.assertLessEqual(int(r["oaDown"]), int(r["oaHit"]))
            self.assertLessEqual(int(r["oaHit"]), int(r["opportunity"]))
            self.assertEqual(int(r["declinedButAided"]) <= int(r["treated"]), True)
        self.assertEqual(set(people.values()), {self.audit["conditions"]})
        self.assertEqual(len(people), 2 * len(report.RULES))
        for r in rows("whole"):
            self.assertEqual(int(r["n"]), 1716 if r["sample"] == "six" else 1144)
            self.assertEqual(int(r["outside"]), int(r["selfSafe"]) + int(r["otherSafe"]))
            self.assertEqual(int(r["dead"]), int(r["selfDead"]) + int(r["otherDead"]))

    def test_weights_reflect_full_tasks(self):
        weights = {r["path"]: F(r["share"]) for r in rows("weights")}
        values = {}
        for r in rows("whole"):
            key = tuple(r[k] for k in ("sample", "grid", "plan", "cue", "policy"))
            values[key, r["path"]] = F(int(r["delivered"]) * 100, int(r["n"]))
        for r in rows("net"):
            if r["metric"] != "delivered":
                continue
            key = tuple(r[k] for k in ("sample", "grid", "plan", "cue", "policy"))
            mean = sum(w * values[key, k] for k, w in weights.items() if k.startswith(r["class"] + "/"))
            self.assertAlmostEqual(float(mean - values[key, "Ref"]), float(r["net"]))
            self.assertTrue(float(r["low"]) <= float(r["net"]) <= float(r["high"]))

    def test_turn_panel(self):
        from strength.egress_view import RULES, dataset

        views = dataset()
        self.assertEqual(len(views), 72)
        self.assertEqual(sum(v["n"] for k, v in views.items() if k.endswith("/all")), self.order["count"])
        for v in views.values():
            self.assertEqual(set(v), {"n", *RULES})

    def test_history_does_not_conflate_a_higher_absolute_result_with_net(self):
        for d, record in ((D, self.audit), (D / "order", self.order)):
            actual = rows("opposite", d) if record["opposite"] else []
            self.assertEqual(record["opposite"], len(actual))
            for r in actual:
                self.assertLess((int(r["first"]) + int(r["second"])) * int(r["net"]), 0)
