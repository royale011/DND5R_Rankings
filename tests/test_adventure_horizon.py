from fractions import Fraction as F
from itertools import product, combinations
from pathlib import Path
import tempfile
import unittest

from strength.adventure import (
    horizon_trials as trial,
    horizon_loadouts as study,
    contribution,
)


class FireClock(unittest.TestCase):
    def test_last_second_and_censored_rescue(self):
        from strength.adventure.horizon_pressure import score

        row = dict(
            cast=False, water=None, buckets=[12, 17, 18, 18], arrivals=[17, 18, None]
        )
        self.assertEqual(score(row, "fixed", 3), (1, 1, False))
        self.assertEqual(score(row, "two", 3), (2, 3, True))
        self.assertEqual(score(row, "three", 3), (1, 1, False))
        self.assertEqual(score(row, "minute", 3), (2, 3, True))
        wet = dict(row, water=3, cast=True, buckets=[])
        self.assertEqual(score(wet, "fixed", 3), (1, 1, False))
        self.assertEqual(score(wet, "six", 3), (2, 3, True))
        self.assertEqual(score(wet, "spell", 3), (2, 3, True))
        self.assertEqual(score(row, "spell", 3), (1, 1, False))
        with self.assertRaises(ValueError):
            score(dict(row, water=1), "two", 3)


class Availability(unittest.TestCase):
    def test_short_rest_cannot_fill_slots_or_replace_always_prepared(self):
        a, b, c = study.EYE, study.LOCK, study.DOOR
        current = {"Invisibility", c}
        book = current | {a, b}
        self.assertTrue(study.reachable(current, set(), book, {a, c}, rest=True))
        self.assertTrue(study.reachable(current, set(), book, {b, c}, rest=True))
        self.assertFalse(study.reachable(current, set(), book, {a, b, c}, rest=True))
        self.assertFalse(
            study.reachable({c}, {"Invisibility"}, book, {a, c}, rest=True)
        )
        self.assertFalse(study.reachable(current, set(), current, {b, c}, rest=True))
        self.assertFalse(study.reachable(current, set(), book, {b, c}, rest=False))
        for n in (0, 1, 2):
            variants = list(study.openings(current, set(), book, n))
            self.assertEqual(any(study.DESIRED <= x for x in variants), n >= 2)
            self.assertEqual(
                any(
                    study.reachable(x, set(), book, study.DESIRED, rest=True)
                    for x in variants
                ),
                n >= 1,
            )
            self.assertEqual(current, {c, "Invisibility"})

    def test_slots_against_independent_assignment(self):
        for supplies in product(range(3), repeat=3):
            items = [r + 1 for r, n in enumerate(supplies) for _ in range(n)]
            for cost in product(range(1, 4), repeat=3):
                possible = any(
                    all(o >= t for o, t in zip(offers, sorted(cost)))
                    for offers in combinations(items, len(cost))
                )
                self.assertEqual(
                    study.slot_plan(iter(supplies), iter(cost)) is not None, possible
                )
        self.assertEqual(
            study.slot_plan([4, 3, 3, 3, 2], [4, 4, 2, 2, 4]), (4, 1, 3, 0, 2)
        )
        for bad in [0, -1, True, 10]:
            with self.assertRaises(ValueError):
                study.slot_plan([4], [bad])

    def test_guard_consistency(self):
        results = {}
        for (level, task, person, variant), group in contribution.matched():
            if task == "guardExtra" and person in (
                "Bard",
                "Bard/College of Eloquence/TCE",
            ):
                before, after, own, ref, move = contribution.decompose(
                    group, contribution.PAIRS["coordination"]
                )
                results[person] = after
                self.assertEqual(before, after)
                self.assertEqual((own, ref, move), (0, 0, 0))
        self.assertEqual(results["Bard"], F(61, 200))
        self.assertEqual(
            results["Bard/College of Eloquence/TCE"] - results["Bard"], F(39, 200)
        )

    def test_missing_vane_and_rejected_inputs(self):
        row = dict(seed=9, saved=2, vane=None)
        self.assertEqual(trial.interval(row), (9, F(13, 30), F(47, 60)))
        for key, value in [("vane", 0), ("saved", True), ("saved", 4)]:
            with self.assertRaises(ValueError):
                trial.interval(dict(row, **{key: value}))
        with self.assertRaises(ValueError):
            trial.summary([], [9, 9])


class RealDay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        path = trial.edition.build(Path(tmp.name))
        wanted = {
            "road",
            "short",
            "occupied",
            "retain-knock",
            "protect-wizard",
            "protect-pact",
            "purchase",
            "small-purse",
            "shop-late",
            "rain",
            "rain-held",
            "observed",
            "response",
            "disclosed",
            "withheld",
        }
        jobs = [r for r in trial.cases(622392) if r["label"] in wanted]
        cls.records = {r["label"]: r for r in trial.one(path, jobs)}
        if set(cls.records) != wanted:
            raise ValueError("missing live case")

    def test_actors_do_not_share_a_picture_or_spend_the_same_slots(self):
        d = self.records
        for k in ("protect-wizard", "protect-pact", "retain-knock"):
            self.assertTrue(d[k]["vane"])
        self.assertEqual(d["protect-wizard"]["stocks"]["warlock"][4], 0)
        self.assertEqual(d["protect-wizard"]["stocks"]["wizard"][3], 3)
        self.assertEqual(d["protect-pact"]["stocks"]["warlock"][4], 2)
        self.assertEqual(d["protect-pact"]["stocks"]["wizard"][3], 1)
        self.assertEqual(len(d["retain-knock"]["swaps"]), 1)
        self.assertEqual(d["occupied"]["untilCast"], d["retain-knock"]["untilCast"])
        self.assertEqual(len(d["occupied"]["paid"]), 1)
        self.assertFalse(d["occupied"]["vane"])
        self.assertTrue(d["observed"]["observed"] > 0)
        self.assertIs(d["observed"]["vane"], True)
        self.assertEqual(d["observed"]["stocks"]["wizard"][3], 0)
        self.assertEqual(
            d["observed"]["beforeObservers"], d["response"]["beforeObservers"]
        )
        self.assertIsNone(d["response"]["vane"])

    def test_physical_window_and_real_report(self):
        d = self.records
        self.assertEqual(d["road"]["report"], "rest-stop")
        self.assertTrue(d["road"]["rest"] and d["road"]["vane"])
        self.assertEqual(d["short"]["report"], "rest-stop")
        self.assertIsNone(d["short"]["rest"])
        self.assertIs(d["short"]["vane"], False)
        self.assertEqual(d["disclosed"]["paid"][0][1:3], ["Knock", 2])
        self.assertIsNone(d["disclosed"]["vane"])
        self.assertEqual(d["withheld"]["swaps"], [])
        self.assertEqual(d["withheld"]["paid"], [])

    def test_limits_and_rescue(self):
        d = self.records
        self.assertTrue(d["rain"]["extinguished"])
        self.assertFalse(d["rain-held"]["extinguished"])
        self.assertEqual(d["rain"]["stocks"]["cleric"][2], 2)
        self.assertEqual(d["rain-held"]["stocks"]["cleric"][2], 3)
        self.assertEqual(d["purchase"]["remainingCp"], 0)
        self.assertTrue(d["purchase"]["vane"])
        for k, money in [("small-purse", 2499), ("shop-late", 2500)]:
            self.assertEqual(d[k]["bought"], 0)
            self.assertIs(d[k]["vane"], False)
            self.assertEqual(d[k]["remainingCp"], money)


class PublicReceipts(unittest.TestCase):
    def test_condition_boundaries(self):
        from strength.adventure.horizon_verify import verify

        self.assertEqual(
            verify(),
            dict(
                days=1664,
                fire=1024,
                extra=256,
                exact=6852,
                replayedLists=False,
                rankingEligible=False,
            ),
        )
