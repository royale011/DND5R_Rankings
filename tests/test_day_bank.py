"""The variable-size schedule is isolated from the signed rankings."""

import csv
import json
import unittest
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import bank_review as review
from strength.adventure import day_bank as bank
from strength.adventure import frozen_note as frozen
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/day-bank-20261218"


class Bank(unittest.TestCase):
    def setUp(self):
        self.a = bank.Day(17, "one", "book", "village", ("rescue",), "measured")
        self.b = bank.Day(17, "two", "book", "tunnel", ("crossing",), "measured")
        self.c = bank.Day(18, "three", "other", "trial", ("out",), "measured")
        self.plan = bank.Plan(4, (17, 18), (self.a, self.b, self.c))

    def test_level_first_paired_exact(self):
        self.assertEqual(
            self.plan.allocation(), {(17, "one"): F(1, 4), (17, "two"): F(1, 4), (18, "three"): F(1, 2)}
        )
        pairs = {
            (lv, k, t, b): (60, 50) if lv == 17 else (25, 50)
            for lv, k in self.plan.allocation()
            for t in ("mixed", "bard")
            for b in (1, 2)
        }
        self.assertEqual(self.plan.pair(pairs), F(-15, 2))
        self.assertEqual(
            replace(self.plan, cases=self.plan.cases[::-1]).pair(pairs), self.plan.pair(pairs)
        )
        missing = dict(pairs)
        missing.pop(next(iter(missing)))
        with self.assertRaises(ValueError):
            self.plan.pair(missing)
        for v in ((1, None), (True, 0), (0, float("nan")), (-1, 50), (101, 1)):
            with self.assertRaises(ValueError):
                self.plan.pair({**pairs, next(iter(pairs)): v})

    def test_blanks_never_redistribute(self):
        p = replace(self.plan, levels=(17, 18, 19, 20))
        self.assertEqual(p.gaps, (19, 20))
        self.assertEqual(sum(p.allocation().values()), F(1, 2))
        with self.assertRaises(ValueError):
            p.scenario({k: 100 for k in p.allocation()}, diagnostic=True)

    def test_variants_and_duplication(self):
        for other in (
            replace(self.a, key="another"),
            replace(self.b, outcomes=self.a.outcomes),
            replace(self.c, status="control"),
            replace(self.c, level=19),
        ):
            with self.assertRaises(ValueError):
                replace(self.plan, cases=(self.a, other))
        with self.assertRaises(ValueError):
            replace(self.plan, excluded=("rescue",))
        with self.assertRaises(ValueError):
            bank.Plan(4, (17, 18), (self.a, replace(self.a, level=18, key="duplicate")))
        self.assertEqual(
            bank.Plan(4, (17, 18), (self.a, replace(self.a, level=18))).book_mass(), {"book": 1}
        )
        for levels in ((16, 17), (17, 17), (18, 17), ()):
            with self.assertRaises(ValueError):
                replace(self.plan, levels=levels)

    def test_no_grade_from_planning_rows(self):
        c = review.candidates()
        self.assertEqual(len(c), 47)
        for t, expected, gaps in ((1, 11, (4,)), (2, 13, (7, 8)), (3, 14, (12, 13)), (4, 15, ())):
            base = review.schedule(t, c)
            self.assertEqual(base.gaps, gaps)
            draft = review.schedule(t, c, extend=True)
            self.assertEqual(len(draft.cases), expected)
            self.assertFalse(draft.gaps)
            self.assertEqual(sum(draft.book_mass().values()), 1)
            with self.assertRaises(ValueError):
                draft.scenario({k: 1 for k in draft.allocation()}, diagnostic=True)
            if t == 4:
                self.assertEqual(base.book_mass()["wdmm"], F(19, 48))
                self.assertEqual(draft.book_mass()["wdmm"], F(67, 240))
                with self.assertRaises(ValueError):
                    base.scenario({k: 1 for k in base.allocation()})

    def test_opposite_directions_are_relative_to_the_matched_substitute(self):
        with (DATA / "impact.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        wizards = [r for r in rows if (r["cohort"], r["team"], r["batch"]) == ("wizard", "mixed", "0")]
        self.assertEqual(len(wizards), 9)
        for r in rows:
            team = float(r["byLevelParty"]) - float(r["oldParty"])
            ref = float(r["byLevelReference"]) - float(r["oldReference"])
            self.assertAlmostEqual(team - ref, float(r["delta"]))
            reversal = (team < -1e-8 and team - ref > 1e-8) or (team > 1e-8 and team - ref < -1e-8)
            self.assertEqual(r["opposite"], str(reversal))
        for r in wizards:
            self.assertLess(float(r["referenceChange"]), float(r["partyChange"]))
            self.assertLess(float(r["partyChange"]), 0)
            self.assertEqual(r["opposite"], "True")

    def test_one_quiver_is_a_control_and_not_an_extra_route(self):
        def read(name):
            with (DATA / name).open(encoding="utf-8-sig") as f:
                return [r for r in csv.DictReader(f) if r["team"] == "both" and r["cohort"] == "routes"]

        rows = read("comparison.csv")
        original = read("quiver-pairs.csv")
        target = review.fighter.SOURCE
        self.assertEqual(len(rows), 3 * 78)
        self.assertEqual(len(original), 3 * 12)
        self.assertTrue(all(target in (r["left"], r["right"]) for r in original))
        changes = {
            batch: {(r["left"], r["right"]) for r in rows if r["batch"] == batch and r["net"] == "True"}
            for batch in ("0", "1", "2")
        }
        self.assertEqual(len(changes["0"]), 11)
        self.assertEqual(changes["0"], changes["1"] & changes["2"] & changes["0"])
        switches = [r for r in rows if target not in (r["left"], r["right"])] + original
        self.assertEqual(sum(r["net"] == "True" for r in switches if r["batch"] == "0"), 10)

    def test_impact_rebuild(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp) / "out"
            report = review.review(folder)
            self.assertFalse(report["rankEligible"])
            for k in [*report["results"], "audit.json"]:
                self.assertEqual((DATA / k).read_bytes(), (folder / k).read_bytes())


class FrozenNote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((DATA / "ferol.json").read_bytes())

    def test_native_reading(self):
        m = self.meta
        self.assertFalse(m["rankEligible"])
        self.assertEqual(m["sources"], frozen.evidence())
        for k, h in m["files"].items():
            self.assertEqual(sha((frozen.HERE / k).read_bytes()), h)
        self.assertEqual(frozen.templates()[0], {k: tuple(x) for k, x in m["faces"].items()})
        with TemporaryDirectory() as tmp:
            for name, key, rows in [
                ("ferol.csv", "report", frozen.report(m["receipts"], m["faces"], m["tools"])),
                ("water.csv", "water", frozen.water_table()),
            ]:
                p = Path(tmp) / name
                frozen.write_csv(p, rows)
                self.assertEqual(p.read_bytes(), (DATA / name).read_bytes())
                self.assertEqual(sha(p.read_bytes()), m[key])

    def test_contest_and_fallback(self):
        self.assertEqual(frozen.oppose(2, False), F(21, 40))
        self.assertEqual(frozen.oppose(2, True), F(553, 800))
        self.assertEqual(frozen.paths((2, 2), True, 5)[1], F(553, 2000))
        self.assertEqual(frozen.paths((2, 2), False, 5)[2], F(1533, 4000))
        self.assertGreater(frozen.oppose(2, False, ties=True), frozen.oppose(2, False))
        self.assertEqual(frozen.paths((5, 7), True, 5)[1], F(10569, 20000))

    def test_role_time_and_language(self):
        def select(duty="regular", t=120, team="mixed", **opt):
            return frozen.decide(frozen.payment_menu(self.meta["receipts"]), duty, team, t, **opt)

        self.assertEqual(select("translation", 72), ("wizard-slot", 72, 1, True))
        self.assertFalse(select("translation", 71)[3])
        self.assertFalse(select("translation", report=False)[3])
        self.assertFalse(select("translation", mention=False)[3])
        self.assertFalse(select("translation", material=False)[3])
        self.assertEqual(select("translation", speaker=False)[0], "no-common-language")
        self.assertEqual(select("regular", 672), ("wizard-ritual", 672, 0, True))
        self.assertFalse(select("regular", 672, book=False)[3])
        self.assertTrue(select("translation", 672, book=False)[3])
        self.assertEqual(select("reference", 666, "bard"), ("bard-ritual", 666, 0, True))
        self.assertEqual(select("translation", 720, "bard"), select("reference", 720, "bard"))

    def test_ice_water_accumulates(self):
        safe = frozen.ice_chest(limit=1, mode="guide")
        self.assertEqual(safe["opened"], F(11, 20))
        two = frozen.ice_chest(limit=2, mode="guide")
        self.assertEqual(two["opened"], F(3127, 4000))
        self.assertLess(two["opened"], 1 - F(9, 20) ** 2)
        self.assertEqual(frozen.ice_chest(limit=3, mode="key")["exhausted"], 0)
        self.assertEqual(frozen.ice_chest(limit=1, mode="key", first_exposed=True)["exhausted"], F(7, 20))
        for mode in ("key", "guard", "guide"):
            for e in (True, False):
                v = frozen.ice_chest(mode=mode, first_exposed=e, limit=10, withdraw=6)
                self.assertEqual(sum(v[k] for k in ("opened", "failedTime", "stopped", "died")), 1)
                if mode != "key":
                    self.assertGreater(v["died"], 0)
        with self.assertRaises(ValueError):
            frozen.ice_chest(mode="key", limit=11)
