"""Predeclared decisions, paired denominators, real prices and held-out endpoints."""

import csv
import gzip
import json
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from types import SimpleNamespace
from unittest import TestCase

from test_roles import member

from strength import choice_view
from strength.adventure import choice_balance as model
from strength.adventure import choice_battle as fight
from strength.adventure import choice_catalog as book
from strength.adventure import choice_chapters as tables
from strength.adventure import choice_climb as route
from strength.adventure import choice_continue as follow
from strength.adventure import choice_days as days
from strength.adventure import choice_extra as extra
from strength.adventure import choice_giant as giant
from strength.adventure import choice_passage as exit_
from strength.adventure import choice_people as people
from strength.adventure import choice_probe as check
from strength.adventure import choice_report as report
from strength.adventure import choice_station as station
from strength.adventure.live_pilot import sha

DATA = choice_view.DIRECTORY


class EqualChoices(TestCase):
    def setUp(self):
        self.a = model.Route("a", ("support", "utility", "a"), "book-a")
        self.b = model.Route("b", ("support", "transport", "b"), "book-b")
        self.c = model.Route("c", ("control", "solo"), "book-c")

    def test_one_vs_many_descendants(self):
        def layout(n):
            return model.Schedule(
                [
                    self.a,
                    self.c,
                    *[model.Route(f"t{i}", ("support", "transport", str(i)), f"t{i}") for i in range(n)],
                ]
            )

        for n in (1, 2, 11, 100):
            plan = layout(n)
            self.assertEqual(plan.nodes["support", "transport"], F(1, 4))
            self.assertEqual(plan.mass["a"], F(1, 4))
            self.assertEqual(plan.mass["c"], F(1, 2))
            self.assertEqual(plan.mass["t0"], F(1, 4 * n))
            result = plan.describe({p: 100 if p.startswith("t") else 0 for p in plan.paths})
            self.assertEqual((result.low, result.point, result.high), (0, 25, 100))

    def test_alias_does_not_vote(self):
        alias = replace(self.a, path="copy")
        plan = model.Schedule([self.a, self.b, alias, self.a])
        initial = model.Cell("a", "x", "party", 40, 10)
        other = model.Cell("b", "x", "party", 20, 10)
        copy = replace(initial, path="copy")
        self.assertEqual(plan.score([initial, other, copy, initial], ["x"]).point, 20)
        with self.assertRaises(ValueError):
            plan.score([initial, other, replace(copy, party=12)], ["x"])

    def test_canonical_overlap_and_unknown_rows_rejected(self):
        for new in (
            replace(self.a, path="copy", decisions=("other",)),
            replace(self.a, history="new"),
            replace(self.a, path="other", history="other"),
            replace(self.a, path="incomplete", decisions=("support",), history="new"),
        ):
            with self.assertRaises(ValueError):
                model.Schedule([self.a, self.b, new])

    def test_no_oracle_switch_between_days(self):
        plan = model.Schedule([self.a, self.b])
        trajectory = [
            model.Cell(p, t, "same", v, 10)
            for p, t, v in [("a", "one", 100), ("a", "two", 0), ("b", "one", 0), ("b", "two", 100)]
        ]
        result = plan.score(trajectory, ["one", "two"])
        self.assertEqual((result.point, result.low, result.high), (40, 40, 40))
        self.assertEqual(plan.score(trajectory, ["one", "two"], job_shares={"one": 0.8, "two": 0.2}).high, 70)

    def test_unpriced_environment_or_missing_level(self):
        plan = model.Schedule([self.a, self.b])
        row = model.Cell("a", "one", "calm", 60, 10)
        for other in (
            replace(row, path="b", environment="danger"),
            replace(row, path="b", replacement=5),
            replace(row, path="x"),
            replace(row, path="b", party=float("inf")),
            row,
        ):
            with self.assertRaises(ValueError):
                plan.score([row, other], ["one"])
        with self.assertRaises(ValueError):
            plan.score([row, replace(row, path="b")], ["one", "two"])

    def test_explicit_decision_weight(self):
        data = [self.a, self.b, self.c]
        plan = model.Schedule(
            data,
            shares={(): {"support": 0.7, "control": 0.3}, ("support",): {"transport": 0.25, "utility": 0.75}},
        )
        self.assertEqual(plan.mass["a"], F(21, 40))
        for s in ({(): {"support": 0.75}}, {(): {"control": 1, "support": 0}}, {("ghost",): {"new": 1}}):
            with self.assertRaises(ValueError):
                model.Schedule(data, shares=s)

    def test_zero_is_a_tie(self):
        self.assertFalse(model.Reading(F(1), F(), F(2), ()).flips)
        self.assertTrue(model.Reading(F(), F(-1), F(2), ()).flips)


class Preparation(TestCase):
    def test_actual_acquisitions_every_level(self):
        for k in book.careers():
            prior = []
            for lv in range(1, 21):
                q = book.request(k, lv)
                self.assertEqual(prior, q["growth"][:-1])
                prior = q["growth"]
                expected = book.read(
                    "class/class-" + k[0].lower() + ".json", "/class/1/preparedSpellsProgression"
                )[lv - 1]
                self.assertEqual(len(set(q["prepared"])), expected)
                if lv < 13:
                    self.assertTrue({"Forcecage", "Teleport"}.isdisjoint(q["prepared"]))
                if lv == 13:
                    self.assertEqual("Teleport" in q["prepared"], k[-1] != "cage")
                if k[0] == "Wizard":
                    self.assertEqual(sum(map(len, prior)), 4 + 2 * lv)
                    self.assertEqual(len({x for z in prior for x in z}), 4 + 2 * lv)
                    self.assertLessEqual(set(q["prepared"]), {x.split("|")[0] for z in prior for x in z})

    def test_two_forms_of_transport_keep_the_same_share(self):
        both = book.bard("control", "both", 13)
        self.assertEqual(
            both["growth"][-1]["replace"], [{"remove": "Faerie Fire|XPHB", "add": "Teleport|XPHB"}]
        )
        self.assertTrue({"Forcecage", "Teleport"} <= set(both["prepared"]))
        self.assertNotIn("Faerie Fire", both["prepared"])
        earlier = book.bard("recover", "cage", 18)
        self.assertNotIn("Teleport", earlier["prepared"])
        self.assertIn("Teleport", book.bard("recover", "cage", 19)["prepared"])

    def test_reading_a_second_book_cannot_change_the_first(self):
        old = book.wizard("pressure", "cage", 13)
        old["growth"][0][0] = "different"
        later = book.wizard("pressure", "cage", 13)
        self.assertNotIn("different", later["growth"][0])
        self.assertIn("Sleep|XPHB", later["growth"][0])
        self.assertIn("Magic Missile|XPHB", extra.missile(1)["growth"][0])
        self.assertNotIn("Magic Missile|XPHB", later["growth"][0])

    def test_no_supplied_deadline(self):
        self.assertEqual(len({*days.old.SEEDS, *days.HOLD, *extra.SEEDS}), 6)
        s = people.cases("all") + people.cases("fresh") + check.cases()
        self.assertEqual(len({i for i, _, _ in s}), 2860)
        for i in range(0, len(s), 286):
            self.assertEqual(len({tuple(sorted(x)) for _, _, x in s[i : i + 286]}), 286)


class Combat(TestCase):
    def game(self):
        party = [member(cls, i=i) for i, cls in enumerate(("Fighter", "Cleric", "Bard", "Monk"))]
        return fight.Clash(party, 100, "square", "mouth", 210)

    def test_no_station_clock_or_impossible_footprint(self):
        self.assertEqual(fight.verify_maps()["primary"], "square")
        g = self.game()
        g.clock.claim(0, 211)
        with self.assertRaises(ValueError):
            g.clock.claim(0, 211)
        self.assertEqual(g.enemy[fight.HUNTER].hp, 187)
        self.assertEqual(g.enemy[fight.SCOUTS[1]].hp, 105)
        self.assertEqual(g.enemy[fight.SCOUTS[0]].stock["snare"], 1)

    def test_trap_checks_once_per_turn_including_downed(self):
        g = self.game()
        p = g.party[0]
        p.life.harm(p.hp)
        g.traps[p.pos] = 220
        g.owner = 0
        g.total = lambda *a: 5
        g.trap(p)
        g.trap(p)
        self.assertEqual((p.life.failed, g.record["trigger"]), (1, 1))
        g.owner = 1
        g.trap(p)
        self.assertEqual(p.life.failed, 2)
        g.tick = 221
        g.trap(p)
        self.assertFalse(p.life.dead)

    def test_disarming_last_trap_ends_relocation(self):
        g = self.game()
        p = g.party[0]
        p.main = True
        p.pace = p.move = 30
        at = p.pos
        g.risk_tiles.add(at)

        def remove(actor):
            actor.main = False
            g.risk_tiles.clear()

        g.inspect_trap = remove
        g.relocate(p, quiet=True)
        self.assertEqual(p.pos, at)
        self.assertFalse(p.main)

    def test_separate_volleys_do_not_repeat_dice_addresses(self):
        d = exit_.Turns(15)
        d.round = 2
        a = d.address("following/0/0")
        d.round = 3
        self.assertNotEqual(a, d.address("following/0/0"))

    def test_provisions_are_individually_assigned(self):
        names = ("Wizard", "Bard", "Cleric", "Paladin")
        bags = route.loadout(names)
        self.assertEqual(Counter(bags[3:19]), dict.fromkeys(range(4), 4))
        self.assertEqual(Counter(bags[19:]), dict.fromkeys(range(4), 2))
        self.assertEqual(len(route.LUGGAGE), len(bags))

    def test_incapacitated_actors_cannot_carry_gear_for_survivors(self):
        crew = [member("Fighter", i=i) for i in range(4)]
        for h in crew[1:]:
            h.life.kill("combat")
        supply = follow.redistribute(crew)
        self.assertIsNotNone(supply)
        self.assertTrue(set(supply) <= {None, 0})
        self.assertEqual(supply[3:19].count(0), 4)
        crew[0].life.kill("combat")
        self.assertIsNone(follow.redistribute(crew))

    def test_no_key_no_return(self):
        g = exit_.Journey.__new__(exit_.Journey)
        g.out = {1, 2}
        g.second = 3
        g.teleported = False
        g.steps = Counter(pieceOut=1)
        g.deadline = lambda: None
        g.finish_walk()
        self.assertEqual((g.steps["missingSecond"], g.steps["delivered"]), (1, 0))

    def test_station_receipt_rejects_alias_or_double_price(self):
        v = Counter(home=1, arrived=1, scroll=1)

        def data():
            return [v[k] for k in station.FIELDS]

        tables.facts("station", data())
        for name in ("arrived", "spell", "delivery"):
            v[name] += 1
            with self.assertRaises(ValueError):
                tables.facts("station", data())
            v[name] -= 1

    def test_cannot_outsource_to_an_unseen_ally(self):
        p = member("Fighter")
        g = SimpleNamespace(party=[p], keeper=0)
        p.active = False
        with self.assertRaises(ValueError):
            station.retrieve(g)

    def test_unsecured_or_missing_actors_rejected(self):
        r = Counter(pending=4)
        giant.check(r)
        for flag in ("delivered", "returned", "engine", "acquired", "crossed", "paid", "hero7"):
            q = r.copy()
            q[flag] = 1
            if flag == "hero7":
                q[flag] = 2
            with self.assertRaises(ValueError):
                giant.check(q)


class Published(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((DATA / "audit.json").read_bytes())
        cls.preview = choice_view.dataset()

    def rows(self, name):
        opener = gzip.open if name.endswith(".gz") else open
        with opener(DATA / name, "rt", encoding="utf-8-sig") as fp:
            yield from csv.DictReader(fp)

    def test_signed_inputs(self):
        spec = report.verify()
        self.assertEqual(len(spec["runs"]), 11)
        self.assertEqual(sha(report.PINS.read_bytes()), self.audit["sources"])
        self.assertEqual(
            self.audit["code"], {f.name: sha(f.read_bytes()) for f in report.HERE.glob("choice_*.py")}
        )
        self.assertIs(self.audit["eligible"], False)
        self.assertIs(self.audit["changesWeights"], False)
        self.assertEqual(set(spec["levels"]["books"]), set(map(str, range(1, 21))))

    def test_all_tables_have_expected_counts(self):
        for f, n, h in self.audit["files"]:
            self.assertEqual(sha((DATA / f).read_bytes()), h)
            self.assertEqual(sum(1 for _ in self.rows(f)), n)

    def test_budget_and_grouping(self):
        entries = list(self.rows("weights.csv"))
        self.assertEqual(len(entries), 11)
        for who in ("Bard", "Wizard"):
            for option in ("with", "without"):
                self.assertEqual(
                    sum(F(r["share"]) for r in entries if r["class"] == who and r["choice13"] == option),
                    F(1, 2),
                )
        self.assertEqual(len({r["history"] for r in entries}), 11)
        wide = self.preview["panels"]
        for d in ("square", "alternating"):
            for t in ("delivered", "returned", "arrived"):
                for arm in ("normal", "all", "own", "release"):
                    for plan in ("now", "wait", "continue"):
                        self.assertIn(f"resume/{t}/{arm}/{plan}/{d}", wide)
        self.assertEqual(len(wide), 137)

    def test_separate_endpoints(self):
        data = self.preview["panels"]
        d = data["resume/delivered/normal/continue/square"]
        self.assertTrue(d["difference"][1] < 0 < d["difference"][2])
        self.assertGreater(data["resume/returned/normal/continue/square"]["difference"][1], 0)
        for key, values in data.items():
            if key.startswith(("tier/", "level/")):
                self.assertEqual(len(values["paths"]), 11)
            for who in ("Bard", "Wizard"):
                point, low, high = values[who]
                self.assertTrue(low <= point <= high)

    def test_mission_coverage_and_pairs(self):
        for scene, goal in (
            ("giant", "delivered"),
            ("resume", "delivered"),
            ("station", "delivery"),
            ("reserve", "delivered"),
        ):
            for v in self.rows(scene + ".csv.gz"):
                self.assertEqual(sum(int(v[k]) for k in ("both", "own", "reference", "neither")), 286)
                self.assertEqual(int(v["own"]) - int(v["reference"]), int(v[goal + "Net"]))
                if scene == "station":
                    self.assertEqual(int(v["home"]), int(v["scroll"]) + int(v["spell"]))
                    self.assertLessEqual(int(v[goal]), int(v["alliance"]))
                    self.assertLessEqual(int(v["arrived"]), 286)
                else:
                    self.assertLessEqual(int(v["returned"]), int(v["delivered"]))
                    self.assertLessEqual(int(v["delivered"]), int(v["pieceOut"]))
                    self.assertEqual(sum(int(v[k]) for k in ("crossed", "dead", "pending")), 4 * 286)

    def test_replacement_and_personal_change(self):
        for r in self.rows("opposite.csv.gz"):
            a = int(r["first"]) + int(r["second"])
            b = int(r["refFirst"]) + int(r["refSecond"])
            self.assertLess(a * (a - b), 0)
            self.assertEqual(a - b, int(r["net"]))

    def test_repeated_sign_is_not_rounding(self):
        cases = list(self.rows("flips.csv.gz"))
        self.assertEqual(len(cases), 972)
        for r in cases:
            if r["bothPanels"] == "1":
                self.assertLess(float(r["negativeMax"]), 0)
                self.assertGreater(float(r["positiveMin"]), 0)
        for r in self.rows("robust.csv"):
            if r["repeats"] == "1":
                self.assertLess(max(map(int, r["negativeVotes"].split("|"))), 0)
                self.assertGreater(min(map(int, r["positiveVotes"].split("|"))), 0)

    def test_no_unpaid_extra_place(self):
        for r in self.rows("after.csv.gz"):
            self.assertEqual(int(r["additional"]), int(r["afterRest"]) + int(r["afterLoss"]))
            self.assertLessEqual(int(r["shortHanded"]), int(r["short"]))
            self.assertLessEqual(int(r["resumeFour"]) + int(r["shortHanded"]), int(r["offers"]))
        for r in self.rows("seventh.csv.gz"):
            if r["plan"] in ("all", "own") and r["path"].endswith("/travel"):
                self.assertIn(r["spell"], ("unused", "Teleport"))

    def test_no_phantom_wizard_book_weight(self):
        for r in self.rows("alternative.csv"):
            self.assertAlmostEqual(float(r["originalGap"]) - float(r["probeGap"]), float(r["change"]) / 3)
        for r in self.rows("more.csv.gz"):
            self.assertEqual(int(r["sleep"]), 0)
