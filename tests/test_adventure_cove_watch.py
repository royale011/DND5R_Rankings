"""Remove a witness, a die, an action, or a sound; no branch may take credit."""

import csv
import unittest
from copy import deepcopy
from fractions import Fraction as F

from strength.adventure import cove_check_odds as odds
from strength.adventure import cove_watch_audit as audit
from strength.adventure import cove_watch_report as study
from strength.adventure import grid_policy as grid


def read(name):
    with (study.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Checks(unittest.TestCase):
    def test_all_die_faces_counted_once(self):
        self.assertEqual(odds.first_pick(False), F(8, 20))
        self.assertEqual(odds.first_pick(True), F(135, 200))
        self.assertEqual(odds.study("first")["arrival"], F(3492, 4000))
        self.assertEqual(odds.study("reserve")["arrival"], F(3534, 4000))
        self.assertEqual(odds.study("ordinary")["arrival"], F(3240, 4000))
        for v in odds.exact():
            self.assertEqual(sum(v[k] for k in ("arrival", "notHidden", "B2")), 1)
            self.assertLessEqual(
                v["arrivalAndFirstPickWithoutInterference"], v["arrival"]
            )

    def test_eligibility_and_coverage(self):
        meta = study.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(meta["openings"], 96)
        self.assertEqual(
            meta["episodes"],
            {"strip": 3584, "task": 3072, "song": 2944, "door": 1024, "credit": 544},
        )

    def test_distinguish_the_two_teams_from_extra_samples(self):
        for row in read("teams"):
            self.assertEqual(row["n"], "32")
            self.assertEqual(
                [
                    row[k]
                    for k in (
                        "wizardOnly",
                        "substituteOnly",
                        "differentStop",
                        "differentPay",
                    )
                ],
                ["0"] * 4,
            )
        self.assertEqual(len(read("cases")), 10624)

    def test_policy_boundaries(self):
        stats = read("summary")

        def total(mode, arm, field):
            return sum(
                int(u[field])
                for u in stats
                if u["role"] == "wizard" and u["grid"] == mode and u["arm"] == arm
            )

        for mode, base, plus in (("square", 28, 64), ("alternating", 49, 65)):
            self.assertEqual(total(mode, "haze-working", "returned"), base)
            self.assertEqual(total(mode, "haze-working-veil", "returned"), plus)
            self.assertEqual(total(mode, "haze-working-veil", "spent"), 96)
            self.assertEqual(total(mode, "haze-working", "west"), 80)
            self.assertEqual(total(mode, "haze-posted", "returned"), 0)
            self.assertEqual(total(mode, "haze-absorbed", "returned"), 25)
            self.assertGreater(total(mode, "haze-posted-veil", "searchFound"), 0)
            self.assertLess(
                total(mode, "haze-posted-veil", "returned"),
                total(mode, "haze-absorbed-veil", "returned"),
            )

    def test_one_loaded_die_per_opening(self):
        lines = read("common")
        for m in grid.MODES:
            same = [v for v in lines if v["grid"] == m and v["role"] == "wizard"]
            for seed in study.store.credit.EXAMPLES:
                examples = [
                    v
                    for v in same
                    if int(v["seed"]) == seed and v["group"] == "example"
                ]
                for order in ("first", "reserve"):
                    self.assertEqual(
                        sorted(int(v["face"]) for v in examples if v["order"] == order),
                        list(range(1, 11)),
                    )
            cases = [v for v in same if v["group"] == "confirmation"]
            self.assertEqual(len(cases), 96)
            self.assertEqual(len({(v["seed"], v["face"]) for v in cases}), 32)


class Witnesses(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keep only the selected cases for destructive checks.
        cls.samples = {}
        data = study.store.restore(study.PUBLIC)
        for phase, _, _, gen in study.store.experiments():
            m, ref, _, _, jobs = next(gen)
            for q, r in zip(jobs, data[phase, m, ref], strict=True):
                if r["seed"] not in (195731001, 195733027, 195733026, 195733002):
                    continue
                w = q["world"]["situation"]["west"]
                key = (
                    phase,
                    r["seed"],
                    q["label"],
                    w["veil"],
                    w.get("gift"),
                    w.get("door"),
                    w.get("donation"),
                )
                cls.samples.setdefault(key, (q, r))

    def sample(self, seed=195731001, veil=False, grant=None):
        return deepcopy(self.samples["song", seed, "working", veil, grant, None, None])

    def reject(self, q, r):
        with self.assertRaises(ValueError) as cm:
            audit.replay("square", False, q, r)
        self.assertNotIsInstance(cm.exception, grid.RangeConflict)

    def test_stealth_is_first_success_only(self):
        q, r = self.sample(seed=195733027, grant="first")
        self.assertEqual(r["stop"], "B2")
        self.assertEqual(r["gift"]["spent"]["total"], 15)
        r["gift"]["spent"]["total"] += 1
        self.reject(q, r)

    def test_no_free_inspiration(self):
        q, r = self.sample(seed=195733027, grant="reserve")
        self.assertEqual(
            (r["gift"]["spent"]["skill"], r["gift"]["spent"]["total"]), ("Tools", 20)
        )
        r["debits"][1][3] = 5
        self.reject(q, r)
        q, r = self.sample(grant="tools")
        r["gift"]["until"] -= 1
        self.reject(q, r)

    def test_spell_needs_real_resources(self):
        q, r = self.sample(veil=True)
        r["after"][1] += 1
        self.reject(q, r)
        q, r = self.sample(veil=True)
        r["con"] = None
        self.reject(q, r)

    def test_no_reaction_before_a_signal(self):
        q, r = self.sample()
        r["log"]["looks"][0]["at"] -= 6
        self.reject(q, r)
        q, r = self.sample()
        r["log"]["signals"].clear()
        self.reject(q, r)

    def test_one_search_has_one_owner(self):
        q, r = self.sample()
        contact = r["log"]["looks"][0]
        contact["cue"]["who"] = "different"
        self.reject(q, r)

    def test_rock_and_pricing_are_not_missing_data(self):
        q, r = self.sample()
        r["stats"][0][1] += 5
        with self.assertRaises(grid.RangeConflict):
            audit.replay("square", False, q, r)
        q, r = self.sample()
        r["log"]["contacts"][0]["senses"][0][1] += 5
        with self.assertRaises(grid.RangeConflict):
            audit.replay("square", False, q, r)

    def test_opening_does_not_grant_the_gem(self):
        q, r = self.sample()
        r["gem"]["holder"] = "rogue"
        self.reject(q, r)
        q, r = self.sample(veil=True)
        r["receipts"] = [e for e in r["receipts"] if e[3] != "west-open"]
        self.reject(q, r)

    def test_road_is_not_an_installation(self):
        q, r = self.sample(seed=195733027, grant="reserve")
        self.assertEqual(r["road"]["gate"]["holder"], "rogue")
        self.assertEqual(r["road"]["other"]["at"], "B13-hoard")
        r["road"]["legs"][-1][2] -= 1200
        self.reject(q, r)

    def test_ambient_noise_has_an_origin(self):
        q, r = deepcopy(
            self.samples["door", 195733027, "working", False, "reserve", "cue", None]
        )
        sample = r["log"]["contacts"][0]
        self.assertEqual(sample["origin"], [240, 245, 0])
        sample["origin"] = sample["point"]
        self.reject(q, r)
