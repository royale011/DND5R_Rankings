"""Public preparation decisions. Keep source and role inputs separate from after-the-fact evidence."""

import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from strength.adventure.departure import routine_evidence as ev
from strength.adventure.departure import routine_preparation as p
from strength.adventure.departure.salsvault import assignments
from strength.adventure.departure.survey_opening import plan
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/routine-preparation-20261218"


class Routine(unittest.TestCase):
    def setUp(self):
        self.card = p.WizardOpening(
            frozenset([p.LANGUAGE, p.ATTACK, "Shield", "Knock"]),
            frozenset([p.LANGUAGE, "Shield"]),
            frozenset(),
            2,
        )

    def choose(self, opening=None, **kwargs):
        return p.prepare_wizard(
            opening or self.card, p.Assignment(**kwargs), unavailable=frozenset()
        ).ordinary

    def test_same_public_input(self):
        self.assertEqual(self.choose(), ("Magic Missile", "Shield"))
        self.assertEqual(self.choose(immediate_translation=True), ("Comprehend Languages", "Shield"))
        self.assertEqual(self.choose(immediate_translation=True, interpreter_available=True), self.choose())
        for hidden in (
            "score",
            "level_target",
            "day",
            "adventure",
            "seed",
            "sentries",
            "hidden_text",
            "successful",
        ):
            with self.assertRaises(TypeError):
                p.Assignment(**{hidden: True})
        with self.assertRaises(ValueError):
            p.Assignment(immediate_translation=1)

    def test_named_commitment_and_grant(self):
        named = replace(self.card, locked=self.card.ordinary)
        self.assertEqual(set(self.choose(named)), set(named.ordinary))
        always = replace(self.card, granted=frozenset([p.ATTACK]))
        self.assertEqual(set(self.choose(always)), set(always.ordinary))
        with self.assertRaises(ValueError):
            replace(self.card, granted=frozenset(["Shield"]))
        with self.assertRaises(ValueError):
            replace(self.card, locked=frozenset(["Knock"]))

    def test_no_refunds_or_unsupported_occupancy(self):
        self.assertEqual(len(self.choose(replace(self.card, capacity=3))), 3)
        with self.assertRaises(ValueError):
            replace(self.card, capacity=5)
        with self.assertRaises(ValueError):
            replace(self.card, capacity=1)
        with self.assertRaises(ValueError):
            replace(self.card, reserve=("Knock", "Knock"))
        with self.assertRaises(ValueError):
            replace(self.card, reserve=("Future",))
        missing = replace(self.card, book=self.card.book - {p.ATTACK})
        self.assertEqual(set(self.choose(missing)), set(missing.ordinary))

    def test_prefix_and_order(self):
        journal = [
            dict(level=1, school=[], **{"class": ["Knock"]}),
            dict(level=2, school=[], **{"class": ["Shield"]}),
        ]
        self.assertEqual(p.reserve_order(journal, 1), ("Knock",))
        self.assertEqual(p.reserve_order(journal, 2)[0], "Shield")
        self.assertEqual(p.reserve_order(journal, 2, recent=False)[0], "Knock")
        with self.assertRaises(ValueError):
            p.reserve_order(journal, 3)
        with self.assertRaises(ValueError):
            p.reserve_order(journal[::-1], 2)

    def test_money_does_not_force_use(self):
        _, menu, drop = plan()
        self.assertIn("Clairvoyance", menu.reconsider.ordinary)
        self.assertNotIn("Clairvoyance", menu.keep.ordinary)
        self.assertEqual(set(menu.keep.ordinary) - set(menu.reconsider.ordinary), {drop})
        with self.assertRaises(ValueError):
            p.after_purchase(self.card, p.Assignment(), before=frozenset(), after=frozenset(["Shield"]))
        named = replace(self.card, locked=self.card.ordinary)
        opt = p.after_purchase(named, p.Assignment(), before=frozenset(["Shield"]), after=frozenset())
        self.assertEqual(opt.keep.ordinary, opt.reconsider.ordinary)
        self.assertEqual(opt.keep.withheld, ())

    def test_observed_reading(self):
        self.assertEqual(assignments()["regular"], assignments()["shared"])
        result = ev.get(DATA / "salsvault.json")
        ev.evidence_sessions(result)
        by = {x["name"]: x for x in result["results"]}
        self.assertEqual(by["regular/read"]["elapsed"], 678)
        self.assertEqual(by["translation/budget-78"]["elapsed"], 78)
        self.assertEqual(by["translation/budget-77"]["method"], "defer")
        self.assertEqual(by["translation/no-book"]["method"], "ritual")
        self.assertEqual(by["regular/no-book"]["method"], "defer")
        self.assertEqual(by["translation/budget-678"]["slots"], [3, 3])
        self.assertEqual(by["shared/read"]["readBy"], "reader")
        self.assertEqual(by["shared/budget-120"]["readBy"], None)
        for duty in ("regular", "translation"):
            loud = by[duty + "/immediate"]
            quiet = by[duty + "/empty-chamber"]
            self.assertEqual(loud["method"], quiet["method"])
            self.assertTrue(loud["alert"])
            self.assertFalse(loud["readBy"])
            self.assertEqual(quiet["readBy"], "wizard")

    def test_familiar(self):
        controls = {(x["prepared"], x["key"]): x for x in ev.get(DATA / "salsvault.json")["familiars"]}
        for prepared in (True, False):
            for k in ("short", "disrupted", "bad-value", "lost"):
                self.assertFalse(controls[prepared, k]["pet"])
            for k in ("already-serves", "ritual"):
                self.assertTrue(controls[prepared, k]["pet"])
            self.assertEqual(controls[prepared, "hour"]["pet"], prepared)
            self.assertEqual(controls[prepared, "book-left"]["pet"], prepared)
            self.assertEqual(controls[prepared, "ritual"]["turns"], 700)
        self.assertEqual(controls[True, "hour"]["slots"], [3, 2])

    def test_all_receipts(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work) / "report"
            ev.summarize(DATA, folder)
            self.assertEqual(ev.get(DATA / "report.json"), ev.get(folder / "report.json"))
            for f in DATA.glob("*.csv"):
                self.assertEqual(f.read_bytes(), (folder / f.name).read_bytes())

    def test_seagrow_aftercare(self):
        from strength.adventure.departure import seagrow_report

        rows = seagrow_report.summarize(DATA)
        for mode, expected in [("whole", (16, 16)), ("hold", (440, 290)), ("active", (342, 213))]:
            for kind, n in zip(("regular", "translation"), expected, strict=True):
                a = [x for x in rows if x["pursuit"] == mode and x["prep"] == kind and x["batch"] == 0]
                self.assertEqual(sum(x["delivered"] for x in a), n)
                self.assertEqual(sum(x["beforeMidnight"] for x in a), 0)
                if mode == "active":
                    self.assertEqual(sum(x["pairs"] for x in a), 1024)
                    self.assertTrue(sum(x["deliveredAfterWaiting"] for x in a) > 0)
                    self.assertTrue(sum(x["allFourReturned"] for x in a) < n)
                    self.assertEqual(sum(x["combatUnresolved"] for x in a), 34 if kind == "regular" else 28)

    def test_gift_is_independent_of_later_delivery_and_cannot_be_awarded_twice(self):
        from strength.adventure.departure import seagrow_report
        from copy import deepcopy

        rows = seagrow_report.load(DATA / "seagrow.json.gz")["results"]
        arrived = next(r for r in rows if r["delivered"])
        open_row = next(r for r in rows if not r["received"])
        invalid = deepcopy(open_row)
        invalid["supply"]["points"] = 0
        with self.assertRaises(ValueError):
            seagrow_report.verify_gift(invalid)
        for key, value in [("points", 65), ("pressure", 32.5)]:
            invalid = deepcopy(arrived)
            invalid["supply"][key] = value
            with self.assertRaises(ValueError):
                seagrow_report.verify_gift(invalid)
        earlier = deepcopy(arrived)
        earlier["delivered"] = None
        earlier["supply"]["onward"].update(tarakAt=None, deliveredBy=None)
        earlier["supply"]["verified"] = None
        seagrow_report.verify_gift(earlier)
