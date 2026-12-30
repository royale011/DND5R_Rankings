"""Current selection, conditional chapter receipts, and frozen analysis consistency."""

import csv
import json
from dataclasses import replace
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from strength.adventure import current_bank as bank
from strength.adventure import landro as engine
from strength.adventure import pyarados as army
from strength.adventure import tier_three_report as report
from strength.adventure.field_challenges import Check
from strength.adventure.inquiry_cards import other_seats
from strength.adventure.live_pilot import sha
from strength.adventure.tier_three_cards import Entry, direct
from strength.storage import ROOT

NOTES = ROOT / "docs/work-notes"
ACTIVE = NOTES / "ironrot-bank-20261219"
DATA = NOTES / "tier-three-20261219"


class Selection(TestCase):
    def test_only_exclude_if_both_conditions_hold(self):
        example = bank.DECISIONS["dynasty"]
        self.assertEqual(example["decision"], "archive")
        self.assertEqual(bank.disposition(dict(example, reports=[])), "pending")
        self.assertEqual(bank.disposition(dict(example, alternatives=[])), "pending")
        self.assertEqual(bank.disposition(dict(example, scope="local")), "isolate")
        for origin in ("community", "project", "original"):
            for state, expected in (("pending", "pending"), ("converged", "retain")):
                fix = {"origin": origin, "result": state, "scope": "same", "finding": "reviewed"}
                self.assertEqual(
                    bank.disposition(dict(example, alternatives=[*example["alternatives"], fix])), expected
                )
        self.assertEqual(bank.DECISIONS["gold"]["decision"], "retain")
        self.assertEqual(bank.DECISIONS["pyarados"]["decision"], "isolate")

    def test_scope_is_independent_of_community_or_project(self):
        case = bank.DECISIONS["dynasty"]
        for origin in ("community", "project"):
            for kind in ("new-goal", "rewrite", "rebuild"):
                proposal = {
                    "origin": origin,
                    "scope": kind,
                    "result": "converged",
                    "finding": "changed basis",
                }

                def decide(*new):
                    return bank.disposition(dict(case, alternatives=[*case["alternatives"], *new]))

                self.assertEqual(decide(proposal), "archive")
                self.assertEqual(decide(proposal, dict(proposal, scope="same")), "retain")
                self.assertEqual(bank.disposition(dict(case, alternatives=[proposal])), "pending")
                self.assertEqual(
                    bank.disposition(dict(case, reports=[], alternatives=[*case["alternatives"], proposal])),
                    "pending",
                )

    def test_exclude_chapter_not_book(self):
        p = bank.plan(3)
        self.assertEqual((len(p.cases), bank.unique(p.cases), p.gaps), (14, 13, ()))
        self.assertEqual({r.key for r in p.cases if r.status == "reference"}, {"3A", "3B", "3C", "3D", "3E"})
        self.assertEqual({r.key for r in p.cases if r.book == "jttrc"}, {"festival", "nightsea", "3D"})
        self.assertEqual({r.key for r in p.cases if r.level == 13}, {"pyarados", "colossus"})
        self.assertTrue(all(r.key != "dynasty" for r in p.cases))
        self.assertEqual(p.allocation()[13, "pyarados"], F(1, 12))
        self.assertEqual(p.allocation()[13, "colossus"], F(1, 12))
        self.assertEqual(p.book_mass()["veor"], F(1, 12))
        self.assertEqual(p.book_mass()["aud"], F(5, 36))
        self.assertEqual(bank.overview(p)["measured"], 0)
        for level in range(11, 17):
            self.assertEqual(sum(x for (lv, _), x in p.allocation().items() if level == lv), F(1, 6))

    def test_archive_only_even_under_another_key(self):
        r = next(r for r in bank.archive.candidates() if r["key"] == "dynasty")
        x = bank.screen([dict(r, key="court")])[0]
        self.assertEqual(x["use"], "仅供复盘")
        rows = bank.candidates()
        with self.assertRaises(ValueError):
            bank.validate(bank.archive.schedule(3, bank.archive.candidates(), extend=True), rows)
        with self.assertRaises(ValueError):
            bank.validate(bank.archive.schedule(3, rows, extend=True), rows)
        with self.assertRaises(ValueError):
            p = bank.plan(3)
            p.scenario({k: 100 for k in p.allocation()}, diagnostic=True)

    def test_alternate_not_extra_day(self):
        a = bank.plan(3)
        b = bank.plan(3, first="censer")
        self.assertEqual(a.allocation(), b.allocation())
        self.assertEqual({d.outcomes for d in b.cases if d.level == 13}, {("colossus",), ("take-censer",)})
        with self.assertRaises(ValueError):
            bank.plan(3, first="both")

    def test_generate(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "selection"
            result = bank.build(target)
            self.assertFalse(result["eligibleForRating"])
            for f in target.iterdir():
                self.assertEqual((ACTIVE / f.name).read_bytes(), f.read_bytes())


class Militia(TestCase):
    def test_immediate_declaration_and_hit_control(self):
        g = army.intervene("Guide")
        self.assertEqual((g.ammo, g.hit, g.joined), (19, F(7, 20), 1))
        self.assertEqual(army.intervene("Guide", needs_hit=True).joined, g.hit)
        self.assertEqual(army.intervene("Guide", distance=81).hit, g.hit**2)
        self.assertEqual(army.intervene("Guide", proficient=True).hit, F(3, 5))
        for args in (
            {"distance": 321},
            {"spent": 20},
            {"hands": False},
            {"clear": False},
            {"can_act": False},
        ):
            attempt = army.intervene("Guide", **args)
            self.assertFalse(attempt.fired)
            self.assertEqual(attempt.ammo, 20 - args.get("spent", 0))
        self.assertFalse(army.intervene("Guard").fired)

    def test_consequences_stop_at_first_intervention(self):
        self.assertEqual(army.trail(0, joined=True), {"Yaris": 46, "Tilda": 46, "Ezkaar": 45})
        self.assertEqual(set(army.trail(1, joined=True).values()), {None})
        self.assertEqual(army.trail(2, joined=True), {"Yaris": 0, "Tilda": 0, "Ezkaar": None})
        self.assertEqual(set(army.trail(3, joined=False).values()), {0})

    def test_clocks(self):
        for pace, n in (("fast", 66), ("normal", 88), ("slow", 132)):
            self.assertEqual(army.crossing(pace, rounds=0)["walk"], n)
        a = army.crossing("normal", rounds=12)
        b = army.crossing("normal", rounds=12, clock="trail")
        self.assertEqual(a["elapsed"], b["elapsed"])
        self.assertEqual((a["flyUpper"], b["flyUpper"]), (0, 0))
        self.assertFalse(a["missed"])
        self.assertTrue(b["missed"])
        self.assertFalse(army.crossing("normal", rounds=11, clock="trail")["missed"])
        self.assertEqual(army.crossing("normal", rounds=2, remaining=91)["flyUpper"], 1)

    def test_concentration(self):
        self.assertEqual(army.flight("last-self", 1), (True, False))
        self.assertEqual(army.flight("last-knight", 1), (False, True))
        self.assertEqual(army.flight("shared", 1, lost_focus=True), (False, False))
        self.assertEqual(army.flight("separate", 1, lost_focus=True), (False, True))
        self.assertEqual(army.flight("shared", 0), (False, False))
        with self.assertRaises(ValueError):
            army.flight("both-free", 10)

    def test_gate_and_assembly(self):
        self.assertEqual(
            army.courtyard(unopposed=99, intervened=True)["militia"], {k: 49 for k in army.COURT}
        )
        self.assertEqual(army.courtyard(unopposed=100, intervened=True)["locals"], 0)
        self.assertEqual(army.door(lock_open=False, called=True, demons_defeated=True, force=28), "locked")
        self.assertEqual(army.door(lock_open=True, called=False, demons_defeated=True, force=24), "barred")
        self.assertEqual(army.door(lock_open=True, called=True, demons_defeated=True, force=None), "open")
        rows = {r["case"]: r for r in report.station()}
        self.assertTrue(rows["reunited"]["handed"])
        self.assertEqual(rows["missing-stone"]["state"], "allied")
        self.assertFalse(rows["missing-stone"]["handed"])
        self.assertEqual(rows["court-only"]["state"], "pending")
        self.assertEqual(rows["unconfirmed"]["state"], "pending")
        self.assertEqual(rows["commander-alone"]["state"], "refused")
        self.assertEqual(rows["ten-quiet-minutes"]["state"], "lost-commander")
        with self.assertRaises(ValueError):
            army.Aftermath(frozenset(["civilian"]), frozenset(), frozenset(), 0, True, True, True)


class Landro(TestCase):
    def test_direct_and_transfer(self):
        s = engine.Engine()
        a, dmg = engine.act(s, 0, "touch", check=14, damage=11)
        self.assertFalse(a.alert)
        self.assertEqual(dmg, 11)
        b, dmg = engine.act(a, 2, "touch", check=15, damage=11)
        self.assertEqual(dmg, 5)
        self.assertTrue(b.view(2)["advance"])
        self.assertEqual(b.view(2)["detonation"], 12)
        with self.assertRaises(ValueError):
            engine.act(s, 0, "transfer")
        with self.assertRaises(ValueError):
            engine.act(replace(s, has_crystal=True), 0, "transfer")
        z, _ = engine.act(replace(s, consent=True, has_crystal=True), 4, "transfer")
        self.assertFalse(z.held)
        self.assertTrue(z.alert)
        self.assertFalse(z.view(4)["advance"])
        self.assertTrue(engine.act(z, 13, "pick-up")[0].held)
        with self.assertRaises(ValueError):
            engine.act(z, 14, "pick-up")

    def test_magic_does_not_pick_up_or_stop_sentinels(self):
        s = engine.Engine()
        a, _ = engine.act(s, 3, "dispel", slot=5, check=14)
        self.assertFalse(a.held or a.alert)
        self.assertTrue(a.view(12)["barrier"])
        b, _ = engine.act(a, 12, "touch")
        self.assertTrue(b.held and b.alert)
        with self.assertRaises(ValueError):
            engine.act(a, 2, "touch")
        with self.assertRaises(ValueError):
            engine.act(a, 13, "touch")
        with self.assertRaises(ValueError):
            engine.act(a, 13, "dispel", check=17)
        bad, _ = engine.act(s, 0, "dispel", slot=4, check=13)
        self.assertIsNone(bad.suppress_until)
        hit, _ = engine.act(s, 0, "damage-sentinel")
        self.assertTrue(hit.alert)
        self.assertIsNone(hit.view(10)["detonation"])

    def test_spell_purchases(self):
        s = other_seats(13)[0]._replace(escape=((), (4, 3, 2), False))
        item = Entry(s, 4, 3, "ordinary", 2)
        self.assertEqual(engine.paid(item), (4, 3, 1))
        self.assertEqual(engine.paid(Entry(s, 5, 5, "pact", 3)), 2)
        with self.assertRaises(ValueError):
            engine.paid(Entry(s))
        with self.assertRaises(ValueError):
            engine.paid(item._replace(charges=1))
        with self.assertRaises(ValueError):
            engine.paid(item._replace(slot=4))
        self.assertEqual(engine.dispel_choice((item, Entry(s, 5, 5, "pact", 3))), 0)
        self.assertEqual(direct({"known": []}), [None, None, "none", 0])

    def test_journey(self):
        p, t, long = engine.travel(Check(7))
        paths = [
            (a + b) * (1 + (min(x, y) + 7 < 15))
            for x, y in product(range(1, 21), repeat=2)
            for a, b in product(range(1, 5), repeat=2)
        ]
        self.assertEqual(t, F(sum(paths), len(paths)))
        self.assertEqual(long, F(sum(n > 8 for n in paths), len(paths)))
        self.assertEqual(p, F(13, 20) ** 2)
        self.assertEqual(engine.travel(Check(7), True)[0], F(13, 20))
        self.assertEqual(engine.travel(Check(7, 10)), (1, 5, 0))

    def test_cost_both_on_success_and_failure(self):
        self.assertEqual(engine.touch_trial((14,)), (1, 1, F(21, 4)))
        self.assertEqual(engine.touch_trial((-6,)), (0, 1, 11))
        p, n, h = engine.touch_trial((2, 2, 2, 1))
        self.assertEqual(p, 1 - F(12, 20) ** 3 * F(13, 20))
        self.assertEqual(n, sum(F(12, 20) ** i for i in range(4)))
        self.assertEqual(engine.wounded((2, 2, 2, 1), 21), (p, 0, 1 - p, h))
        self.assertEqual(engine.wounded((2, 2, 2, 1), 1)[:3], (0, 1, 0))

    def test_same_actor_retries_use_previous_hp(self):
        # With a single HP left even the minimum successful damage causes a pause.
        self.assertEqual(engine.one_volunteer(14, 1, 0)[:3], (0, 1, 0))
        self.assertEqual(engine.one_volunteer(-6, 21, 20)[:4], (0, 0, 1, 1))
        won, down, actions, harm = engine.rotate((2, 2, 2, 1), 21)
        self.assertGreater(won, engine.touch_trial((2, 2, 2, 1))[0])
        self.assertAlmostEqual(float(down), 0.09526, places=5)
        self.assertGreater(actions, 2)
        self.assertGreater(harm, 18)
        with self.assertRaises(ValueError):
            engine.one_volunteer(1, 21, 21)


class Archive(TestCase):
    def read_rows(self, f):
        with (DATA / f).open(encoding="utf-8-sig") as stream:
            return list(csv.DictReader(stream))

    def test_audit(self):
        report.verify()
        record = json.loads((DATA / "audit.json").read_bytes())
        self.assertFalse(record["eligibleForRating"])
        self.assertEqual(record["source"], sha(report.PINS.read_bytes()))
        for f, sig in record["scripts"].items():
            self.assertEqual(sha((report.HERE / f).read_bytes()), sig)
        for k, (count, h) in record["files"].items():
            f = k + ".csv"
            self.assertEqual(sha((DATA / f).read_bytes()), h)
            self.assertEqual(len(self.read_rows(f)), count)

    def test_all_identities(self):
        data = self.read_rows("party.csv")
        self.assertEqual(len(data), 1096)
        self.assertEqual(len({(r["identity"], r["variant"], r["anchor"]) for r in data}), len(data))
        self.assertEqual(sum(r["role"] == "build" for r in data), 20)
        for r in data:
            self.assertEqual(r["guideJoinsNet"], "0")
            self.assertGreaterEqual(float(r["fourTurns"]), float(r["firstTouch"]))
            self.assertGreaterEqual(float(r["afterCast"]), float(r["fourTurns"]))
            self.assertLessEqual(float(r["afterHarm"]), float(r["psychic"]))
            for suffix in ("8", "12"):
                self.assertLessEqual(float(r["hp" + suffix]) + float(r["pause" + suffix]), 100.000002)
        flips = self.read_rows("opposite.csv")
        self.assertTrue(all(float(r["party"]) * float(r["net"]) < 0 for r in flips))
        self.assertEqual(
            sum(int(r["opposite-up"]) + int(r["opposite-down"]) for r in self.read_rows("directions.csv")),
            len(flips),
        )
