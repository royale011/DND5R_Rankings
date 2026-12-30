"""Departure and return remain one clock, including decisions taken away from the site."""

import json
import unittest
from collections import Counter
from fractions import Fraction
from types import SimpleNamespace as Obj
from unittest.mock import Mock

from strength.adventure import sortie_access as access
from strength.adventure import sortie_board as board
from strength.adventure import sortie_choices as choices
from strength.adventure import sortie_clock as clock
from strength.adventure import sortie_repeat as holdout
from strength.adventure import sortie_report as report
from strength.adventure import sortie_results as results
from strength.adventure import sortie_return as travel
from strength.adventure.field_challenges import Check
from strength.adventure.fort_units import G
from strength.adventure.grid_policy import RangeConflict, choose, consistent
from strength.adventure.rescue_targets import Casualty
from strength.adventure.watch_signal import ROAD


class Rules(unittest.TestCase):
    def test_chance(self):
        self.assertEqual(choices.language.chance(), Fraction(107, 330))
        self.assertEqual(sum(choices.language.mass(i, choices.language.chance()) for i in range(16)), 1)

    def test_only_free_choice_at_creation(self):
        for i in range(16):
            for k in range(4):
                self.assertEqual(choices.assign(i, k, "late"), i)
                self.assertEqual(choices.assign(i, k, "fill"), i or 1 << k)
                self.assertEqual(choices.assign(i, k, "speaker"), i | 1 << k)
                self.assertEqual(choices.assign(i, k, "sole"), 1 << k)

    def test_one_bonus_and_advantage(self):
        q = Obj(tools=True, reliable=False, actor={"Sleight": Check(7, trained=True), "Tools": Check(7)})
        test = access.lock(q)
        self.assertEqual((test.modifier, test.advantage), (7, True))
        self.assertEqual(access.chance(test, 1), Fraction(16, 25))
        self.assertEqual(access.chance(test, 3), 1 - Fraction(9, 25) ** 3)
        q.actor["Sleight"] = Check(15, trained=True)
        q.actor["Tools"] = Check(10)
        q.reliable = True
        self.assertEqual(access.lock(q), Check(15, 10, True, True))
        self.assertEqual(access.chance(access.lock(q), 1), 1)

    def test_no_phantom_proficiency(self):
        q = Obj(tools=False, reliable=False, actor={"Sleight": Check(5), "Tools": Check(3)})
        self.assertEqual(access.lock(q), Check(5))
        self.assertFalse(access.kit("Fighter")[0])
        self.assertTrue(access.kit("Rogue")[0])
        with self.assertRaises(ValueError):
            access.chance(Check(5), 11)

    def test_ability_and_cost_separate(self):
        crew = [
            Obj(
                i=0,
                awake=True,
                rage=False,
                silenced=False,
                available={"Teleport"},
                slots=[0] * 6 + [1],
                level=lambda c: 13 if c == "Wizard" else 0,
            )
        ]
        f = Obj(
            committed_trip=True, logbook=Counter(spentScroll=1), party=crew, passengers=(0,), owner_scroll=0
        )
        self.assertEqual(list(travel.eligible(f)), [(0, "slot")])
        crew[0].slots[6] = 0
        self.assertEqual(list(travel.eligible(f)), [])
        f.logbook = Counter(slot=1)
        self.assertEqual(list(travel.eligible(f)), [(0, "scroll")])
        f.owner_scroll = 2
        self.assertEqual(list(travel.eligible(f)), [])
        crew[0].awake = False
        f.owner_scroll = 0
        self.assertFalse(list(travel.eligible(f)))

    def test_receiver_may_not_read(self):
        self.assertEqual(travel.keeper(Obj(field=Obj(courier=2, owner_scroll=0))), 2)
        with self.assertRaises(ValueError):
            travel.keeper(Obj(field=Obj(courier=None, owner_scroll=2)))

    def test_mishap_then_at_destination(self):
        roller = Mock()
        roller.d.side_effect = [43, 9, 74]
        roller.damage.side_effect = [5, 21]
        self.assertEqual(travel.transit(roller, "once"), ("on", [5, 21], 0, 0))
        self.assertEqual(roller.damage.call_count, 2)
        self.assertEqual(len({a.args[0] for a in roller.d.call_args_list}), 3)

    def test_known_does_not_mean_safe(self):
        def roll(n):
            x = Mock()
            x.d.side_effect = [n, 8]
            x.damage.return_value = 12
            return x

        self.assertEqual(travel.transit(roll(44), "once")[0], "similar")
        self.assertEqual(travel.transit(roll(73), "once"), ("off", [], 12, 8))
        self.assertEqual(travel.transit(roll(54), "casual")[0], "on")
        self.assertEqual(travel.transit(roll(1), "linked")[0], "on")
        self.assertEqual(travel.walk_time(), 1000)
        self.assertEqual(travel.walk_time("fast"), 750)

    def test_clock_suffix(self):
        g = Obj(
            office=4,
            boss=4,
            order=[(0, 0, x) for x in ["command", "pair", 1, 2, "guard", 0, 3]],
            departed_ids={0, 1, 2, 3},
            tick=7,
            first_actor=1,
            charged={(k, 7) for k in ("command", *G, 1)},
        )
        self.assertEqual(clock.remaining(g, True), [2, 5, 6, 7, 8, 0, 3])
        g.charged.add(("guard", 7))
        with self.assertRaisesRegex(ValueError, "initiative"):
            clock.remaining(g, True)

    def test_s3_closed_and_breach(self):
        for m in ("square", "alternating"):
            self.assertEqual(board.audit(m, ROAD)["breach"], 3)
            self.assertFalse(board.sight(m, (0, 6), 1, (4, 10), 1, 60, board.layout(ROAD, False)))
            self.assertTrue(board.sight(m, (0, 6), 1, (4, 10), 1, 60, board.layout(ROAD, True)))
            self.assertFalse(board.sight(m, (-4, 9), 1, (4, 10), 1, 60, board.layout(ROAD, True)))
            for i in range(32):
                for placement in ("opening", "south"):
                    self.assertEqual(len(set(board.poses(i, placement))), 5)

    def test_ruler_does_not_depend_on_success(self):
        profiles = {m: {1: True, 2: True} for m in ("square", "alternating")}
        audit = lambda m, k, v: consistent(v, "geometry")
        profiles["square"][1] = False
        self.assertEqual(choose(profiles, audit)["primary"], "alternating")
        profiles["alternating"][2] = False
        with self.assertRaises(RangeConflict):
            choose(profiles, audit)

    def test_aid_does_not_duplicate_divine_bonus(self):
        p = Obj(
            card=Obj(school="Life"),
            level=lambda _: 13,
            used=[("Mass Cure Wounds", 5)],
            spent=True,
            i=0,
            life=Casualty(50, 1, True),
        )
        q = Obj(i=1, life=Casualty(50, 1, True))
        for x in (p, q):
            x.hp = x.life.hp

        def heal(_, target, amount, name):
            target.life.heal(amount)
            target.hp = target.life.hp

        log = []
        holdout.life_heal(Obj(tick=2, heal=heal), p, [p, q], "Mass Cure Wounds", 5, 20, log)
        self.assertEqual((p.hp, q.hp), (35, 28))
        self.assertEqual(len(log), 2)
        with self.assertRaises(ValueError):
            holdout.life_heal(Obj(tick=2, heal=heal), p, [q], "Mass Cure Wounds", 6, 18, log)

    def test_battle_never_credits_an_unattended_trade(self):
        for stop in ("window", "fallen"):
            self.assertFalse(travel.delivered(Obj(finished=stop), 0))
        self.assertFalse(travel.delivered(Obj(finished="cleared", station=Obj(defeated=set())), 0))

    def test_checked_unconscious_is_not_automatically_dead(self):
        g = Obj(finished=None, party=[Obj(hp=0, active=True, life=Obj(dying=True))])
        self.assertIsNone(clock.fate(g))
        g.party[0].life.dying = False
        self.assertEqual(clock.fate(g), "fallen")
        g.finished = "cleared"
        self.assertEqual(clock.fate(g), "clear")


class Evidence(unittest.TestCase):
    def test_sources_and_tables(self):
        report.verify()
        info = report.public()
        self.assertEqual(info["grid"]["selection"], {"primary": "square", "quarantined": {}})
        self.assertFalse(info["rankEligible"])
        for f, n, _ in info["files"]:
            self.assertEqual(len(results.rows(report.PUBLIC / f)), n)

    def test_cohorts_and_paired_ref(self):
        for table, n in (("pilot", 15), ("roster", 548)):
            entries = results.rows(report.PUBLIC / (table + ".csv.gz"))
            self.assertEqual(len(entries), n * 2 * len(results.ARM))
            control = {(q["plan"], q["mode"]): q for q in entries if q["identity"] == "Ref"}
            for r in entries:

                def x(k, r=r):
                    return int(r[k])

                self.assertEqual(x("n"), 572)
                self.assertEqual(x("team") + x("open") + x("dead"), 2288)
                self.assertEqual(x("team"), x("personal") + x("others"))
                self.assertEqual(x("slot") + x("scroll"), x("paid"))
                self.assertEqual(x("off") + x("similar") + x("on"), x("paid"))
                self.assertLessEqual(x("returnMet"), x("returnClear"))
                self.assertLessEqual(x("arrived"), x("on"))
                self.assertLessEqual(float(r["lowerPP"]), float(r["teamPP"]))
                self.assertLessEqual(float(r["teamPP"]), float(r["upperPP"]))
                for key in results.RATES:
                    self.assertEqual(x(key) - int(control[r["plan"], r["mode"]][key]), x(key + "Net"))

    def test_events(self):
        selected = Counter()
        for r in results.rows(report.PUBLIC / "events.csv.gz"):
            if r["method"] == "scroll":
                self.assertEqual(r["reader"], r["payer"])
                self.assertEqual(r["priorScroll"], "0")
            if r["met"] == "1":
                self.assertEqual(r["stop"], "cleared")
                self.assertEqual(r["remaining"], "0")
                self.assertEqual(r["metNor"], "1")
                self.assertGreater(int(r["norHP"]), 0)
                self.assertTrue(int(r["safe"]) >> int(r["deliveredBy"]) & 1)
                if r["recovered"] == "0":
                    self.assertEqual(r["courier"], r["deliveredBy"])
                if r["sample"] == "roster" and r["mode"] == "square" and r["plan"] == "wait":
                    selected[r["seed"]] += 1
        self.assertEqual((len(selected), sum(selected.values())), (43, 385))

    def test_direction_is_not_empty(self):
        data = report.public()
        ledger = results.rows(report.PUBLIC / "history.csv")
        rows = results.rows(report.PUBLIC / "opposite.csv.gz")
        self.assertEqual(data["comparisons"], sum(int(r["n"]) for r in ledger[-5:]))
        self.assertEqual(len(rows), data["reversals"])
        self.assertEqual(sum(int(r["both"]) for r in rows), data["both"])
        self.assertEqual([int(r["n"]) for r in ledger[-2:]], [1120, 126])
        self.assertTrue(
            all((Fraction(t["first"]) + Fraction(t["second"])) * Fraction(t["net"]) < 0 for t in rows)
        )

    def test_prompt_and_late_hint(self):
        table = results.rows(report.PUBLIC / "briefing.csv")
        days = {(r["identity"], r["mode"], r["plan"]): r for r in table}
        for r in table:
            if r["plan"] == "late":
                base = days[r["identity"], r["mode"], "rolled"]
                self.assertEqual({**r, "plan": "rolled"}, base)
        q = results.rows(report.PUBLIC / "lock.csv")
        self.assertEqual(len(q), 64)
        for r in q:
            self.assertLessEqual(float(r["try1"]), float(r["try3"]))
            self.assertLessEqual(float(r["try3"]), float(r["try10"]))
            self.assertLessEqual(float(r["try10"]), float(r["ready"]))

    def test_long_rest_is_separate(self):
        from strength.adventure import pyarados_followup as post
        from strength.adventure.chain_catalog import read
        from strength.adventure.live_pilot import sha
        from strength.adventure.validation import digest

        folder = post.PUBLIC
        q = json.loads((folder / "audit.json").read_bytes())
        self.assertFalse(q["rankEligible"])
        self.assertEqual(q["source"], sha((report.PUBLIC / "audit.json").read_bytes()))
        self.assertEqual(q["script"], sha((report.HERE / "pyarados_followup.py").read_bytes()))
        for file, p, h in q["sources"]:
            self.assertEqual(digest(read(file, p)), h)
        f, n, h = q["table"]
        self.assertEqual(h, sha((folder / f).read_bytes()))
        r = results.rows(folder / f)
        self.assertEqual(len(r), n)
        for row in r:
            if int(row["handed"]):
                self.assertTrue(int(row["reached"]) and int(row["restCast"]))
                self.assertGreaterEqual(int(row["delay"]), 16 * 600 + 8 * 600 + travel.walk_time())
                self.assertEqual(row["restRank"], "7")
            if not int(row["afterRestSlot"]):
                self.assertEqual(row["restCast"], "0")
        self.assertEqual(
            {row["seed"] for row in r if row["mode"] == "square" and int(row["handed"])}, {"7627130205"}
        )

    def test_unseen_validation(self):
        rows = results.rows(report.PUBLIC / "repeat.csv")
        self.assertEqual({int(r["batch"]) for r in rows}, set(holdout.FRESH))
        self.assertTrue(all(int(r["n"]) == 286 for r in rows))
        self.assertEqual(sum(int(r["met"]) for r in rows), 0)
        evidence = results.rows(report.PUBLIC / "replication.csv")
        self.assertTrue(
            any(r["sample"] == "case" and r["plan"] == "treatLife" and int(r["met"]) for r in evidence)
        )

    def test_view(self):
        from strength import sortie_view as view

        self.assertIn("clear", view.KEYS["roster"])
        self.assertEqual(view.render(), view.PAGE.read_bytes())
        self.assertEqual(
            {k: len(z) for k, z in view.model()["sheets"].items()},
            {"roster": 548, "pilot": 15, "briefing": 16, "lock": 16},
        )
