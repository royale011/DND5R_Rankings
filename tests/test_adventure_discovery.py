"""Candidate coverage is a different question from the acting team's preference."""

import gzip
import json
import sys
import unittest
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from itertools import permutations
from pathlib import Path
from unittest.mock import patch

from strength.adventure.validation import digest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "tools/adventure_assignment/discovery"
PUBLIC = ROOT / "docs/work-notes/discovery-20261230"


def get(name):
    f = PUBLIC / name
    return json.loads(
        gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
    )


class Discovery(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(sys.modules))
        self.enterContext(
            patch.object(sys, "path", [str(LAB), str(LAB.parent), *sys.path])
        )
        import inspect_plans
        import isolate
        import offers

        self.api = offers
        self.bound = isolate
        self.check = inspect_plans
        self.scene = [
            2,
            False,
            [
                [i, [x, y, 85], [max(0, min(x, 5)), y, 85], 30, 400, True, True]
                for i, (x, y) in enumerate(((0, 5), (5, 5), (-5, 10), (10, 10)))
            ],
        ]

    def calculate(self, s, rounds=1):
        current, alt, people = self.bound.parse(s)
        offers = self.bound.bindings(current)
        _, _, plans = self.api.discover(
            people, offers, self.bound.GOAL, self.bound.PRIOR, rounds, alt
        )
        self.assertEqual(set(plans), self.check.legal(s, rounds))
        return plans

    def test_no_inherited_preference(self):
        normal = self.calculate(self.scene)
        self.assertEqual(len(normal), 16)
        for alt in (True, False):
            for order in permutations(self.scene[2]):
                self.assertEqual(self.calculate([2, alt, order]), normal)
        altered = deepcopy(self.scene)
        altered[0] = 41
        for row in altered[2]:
            row[0] = 21 + row[0] * 10
        self.assertEqual(
            self.calculate(altered),
            tuple((21 + a * 10, 21 + b * 10, c) for a, b, c in normal),
        )

    def test_no_scores_or_preferred_pair(self):
        import source

        folder = ROOT / "docs/work-notes/assignment-20261230"
        v = next(
            iter(json.loads((folder / "cases.json").read_bytes())["examples"].values())
        )["context"]
        before = source.project(v, "square")
        for key in ("quick", "base", "payer", "resources", "reason", "teleport", "at"):
            v.pop(key)
        self.assertEqual(before, source.project(v, "square"))
        self.assertEqual(len(self.calculate(before)), 16)

    def test_nothing_shared_but_a_slot(self):
        owner, alt, people = self.bound.parse(self.scene)
        needs = self.bound.bindings(owner)
        stage = self.bound.PRIOR
        unrelated = self.api.Need("unrelated", None, 0, stage)
        with_extra = needs + (unrelated, replace(needs[1], window="later"))
        actors, n, plans = self.api.discover(
            people, with_extra, self.bound.GOAL, stage, 1, alt
        )
        self.assertEqual((n, plans), (16, self.calculate(self.scene)))
        self.assertEqual(len(actors), 2)
        singles = self.api.discover(people, with_extra, ("cargo",), stage, 1, alt)
        self.assertEqual(singles[1], 4)
        for bad in (
            needs[:1],
            needs + (needs[0],),
            [replace(needs[1], owner=19), needs[0]],
        ):
            with self.assertRaises(ValueError):
                self.api.discover(people, bad, self.bound.GOAL, stage, 1, alt)
        with self.assertRaises(ValueError):
            self.api.discover(
                people, with_extra, (*self.bound.GOAL, "unrelated"), stage, 1, alt
            )

    def test_priced_cross_product(self):
        s = deepcopy(self.scene)
        self.assertEqual(self.calculate(s, 0), tuple((2, k, 0) for k in range(4)))
        s[2][1][4] = 399
        # Can attempt and fill the already reserved cargo space, cannot take a second load.
        self.assertEqual(len(self.calculate(s)), 12)
        self.assertIn((0, 1, 1), self.calculate(s))
        self.assertNotIn((1, 1, 1), self.calculate(s))
        s[2][0][6] = False
        self.assertEqual(len(self.calculate(s)), 9)
        s[2][2][5] = False
        self.assertEqual(len(self.calculate(s)), 3)
        current, alt, people = self.bound.parse(self.scene)
        a, b = self.bound.bindings(current)
        # A one-unit non-prepaid burden is enough to rule out some combined options.
        _, tried, plans = self.api.discover(
            people,
            [replace(a, transfer_load=1), b],
            self.bound.GOAL,
            self.bound.PRIOR,
            1,
            alt,
        )
        self.assertEqual((tried, len(plans)), (16, 13))

    def test_contact_range_and_incomplete_evidence(self):
        s = deepcopy(self.scene)
        s[2][3][1] = s[2][3][2] = [15, 10, 85]
        self.assertEqual(len(self.calculate(s)), 12)
        s[2][2][3] = 5
        with self.assertRaises(ValueError):
            self.calculate(s)
        s = deepcopy(self.scene)
        s[2][1][2] = s[2][0][2]
        with self.assertRaises(ValueError):
            self.calculate(s)
        full = list(self.calculate(self.scene))
        for lost in (full[1:], full[:-1] + full[:1], [(0, 0, 0)] + full[1:]):
            with self.assertRaises(ValueError):
                self.check.ensure(self.scene, lost)

    def test_dont_apply_test_outcomes_as_a_filter(self):
        old = Counter(same=10, key=7, touch=8)
        for value in [0, 10, 20]:
            summary = self.check.estimate(old, Counter(fast=value, same=10))
            self.assertEqual(summary["eitherCut"], 1)
            self.assertEqual(summary["jointRetained"], 1)


class Archived(unittest.TestCase):
    def test_independent_positions(self):
        x = get("coverage.json")
        self.assertFalse(x["eligible"])
        for g, ready, split, exclusive in (
            ("square", 11658, 9799, 841),
            ("alternating", 11645, 9764, 794),
        ):
            z = x["verified"][g + "/both"]
            self.assertEqual(
                (z["n"], z["ready"], z["different"], z["unique"]),
                (23452, ready, split, exclusive),
            )
            self.assertEqual(z["plans"], 16 * ready)
            self.assertEqual(z["fixed"], 4 * split + (ready - split))
            self.assertEqual(z["oneActor"] + z["twoActors"], z["plans"])
            self.assertEqual(z["fixed"] + z["more"], z["plans"])
            self.assertEqual(
                z["negativeSinglesPositivePair"], 17 if g == "square" else 16
            )
            for name, value in z.items():
                if name == "negativeSinglesPositivePair":
                    continue
                self.assertEqual(
                    sum(row[name] for grid, _, _, row in x["roles"] if grid == g), value
                )
        for g, a, b, kind, m in x["exclusions"]:
            self.assertNotEqual(a, b)
            self.assertEqual(m["jointRetained"], m["positions"])
            self.assertLessEqual(m.get("eitherOnly", 0), m["unique"])
            if kind == "all" and a == 0:
                self.assertEqual(m["eitherOnly"], 481)
            if kind == "all" and a == 1:
                self.assertEqual(m.get("eitherOnly", 0), 0)

    def test_new_solutions_both_directions(self):
        s = get("trial.json")
        cases = get("cases.json.gz")
        self.assertFalse(s["eligible"])
        self.assertEqual(s["coverage"], digest(get("coverage.json")))
        self.assertEqual(s["checked"], digest(cases))
        self.assertEqual(len({j for j, *other in cases}), 78)
        for g, expected, only_old in (("square", 3, 3), ("alternating", 2, 1)):
            found = old_alone = 0
            for j, i, num, crew, both in cases:
                trial = both[g]
                rows = trial["choices"]
                self.assertEqual(
                    {tuple(p[0][:2]) for p in rows},
                    {(a, b) for a in range(4) for b in range(4)},
                )
                for (a, b, c), arm, x, stamp, items, masks in rows:
                    self.assertEqual(c, int(a != trial["owner"]))
                    self.assertEqual(x["delivered"], int(masks[4] > 0))
                    self.assertEqual(x["safe"] + x["dead"] + x["open"], 4)
                    self.assertEqual(
                        arm, "prior" if {a, b} <= set(trial["priorActors"]) else "new"
                    )
                successful = {row[1] for row in rows if row[2]["delivered"]}
                found += successful == {"new"}
                old_alone += successful == {"prior"}
            self.assertEqual((found, old_alone), (expected, only_old))

    def test_single_carrier_is_not_sufficient(self):
        x = get("counterexample.json")
        self.assertTrue(x["selectedByOutcome"])
        failures = []
        for j, i, mode, found, checks, info in x["tests"]:
            self.assertEqual({a for (a, b, _), *_ in checks if a == b}, set(range(4)))
            winners = [(a, b) for (a, b, _), _, z, _ in checks if z["delivered"]]
            self.assertTrue(any(a != b for a, b in winners))
            self.assertEqual(found, any(a == b for a, b in winners))
            if not found:
                failures.append((j, i, mode))
        self.assertEqual(len(x["tests"]), 12)
        self.assertEqual(len(failures), 4)
        self.assertEqual({i for i, _, _ in failures}, {170, 508, 516})
