"""The raid is an alternative plan. A kill cannot produce a missing physical item."""

import json
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import contest_audit as audit
from strength.adventure import contest_report as report
from strength.adventure import contest_scores as grade
from strength.adventure import grid_policy as policy
from strength.adventure.reach_edition import REF, WIZARD


class Consequences(unittest.TestCase):
    def test_two_distinct_deliveries(self):
        secure = grade.scores(3, True, False, True)
        victory = grade.scores(3, True, True, True)
        effect = grade.compare(victory, secure)
        self.assertEqual(effect["day"]["score"], 0)
        self.assertEqual(effect["pirates"]["score"], 100)
        self.assertEqual(grade.compare(victory, victory)["pirates"]["score"], 0)
        self.assertEqual(grade.scores(3, False, True, True)["day"]["score"], 65)
        self.assertEqual(grade.scores(0, True, True, True)["day"]["score"], 35)

    def test_pending_is_not_loss(self):
        unresolved = grade.scores(3, None, True, False)
        self.assertEqual(unresolved["pirates"]["score"], 100)
        self.assertEqual(unresolved["day"], {"score": None, "low": 65, "high": 100})
        interrupted = grade.scores(3, None, False, False)
        self.assertIsNone(interrupted["pirates"]["score"])
        self.assertEqual(
            grade.average([interrupted["pirates"], unresolved["pirates"]]),
            [None, 50, 100],
        )
        self.assertEqual(
            grade.compare(interrupted, unresolved)["pirates"],
            {"score": None, "low": -100, "high": 0},
        )
        for illegal in (True, -1, 4):
            with self.assertRaises(ValueError):
                grade.scores(illegal, False, False, True)


class Contest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = report.restore(report.PUBLIC)
        index = json.loads((report.PUBLIC / "inputs.json").read_bytes())
        cls.rows, cls.decision = report.admit(index, cls.runs)

    def case(self, seed, group="exploration", kind="clear", mode="square"):
        choices = [
            (k, v)
            for k, v in self.rows[mode].items()
            if k[0] == WIZARD and k[2] == group and k[4] == kind and k[-1] == seed
        ]
        self.assertEqual(len(choices), 1)
        k, (q, r) = choices[0]
        return k, deepcopy(q), deepcopy(r)

    def test_public_receipts(self):
        facts = report.verify()
        self.assertEqual(
            (facts["runs"], facts["paired"], facts["previous"]), (4252, 2310, 108)
        )
        self.assertFalse(facts["rankEligible"])
        self.assertEqual(self.decision, {"primary": "square", "quarantined": {}})

    def test_prepared_reserves_and_physical_return(self):
        _, _q, r = self.case(9146374)
        self.assertTrue(r["battle"]["combat"]["victory"])
        self.assertTrue(r["vane"])
        self.assertEqual([e[3] for e in r["travel"]], ["B13-entry"] * 2 + ["cove"] * 2)
        self.assertEqual(grade.measure(r)["pirates"]["score"], 100)
        r["paid"].pop()
        with self.assertRaises(ValueError):
            audit.check_payment(r)
        _, _, r = self.case(9146374)
        r["port"]["items"][1]["mounted"] = None
        with self.assertRaises(ValueError):
            audit.check_items(r)
        _, _, r = self.case(9146374)
        r["knowledge"]["relay"] = None
        with self.assertRaisesRegex(ValueError, "borrowed survey"):
            audit.check_trip(r, "square")

    def test_late_care_cannot_skip_expiry_or_installation(self):
        _, _, r = self.case(9146242)
        gem = r["port"]["items"][1]
        self.assertTrue(r["vane"])
        self.assertLess(gem["departure"], 61200)
        self.assertGreater(gem["mounted"], 61200)
        self.assertFalse(r["port"]["strict"])
        self.assertIn("end-sapphire-hand", [x[2] for x in gem["custody"]])
        self.assertTrue(any(t[1] == "medicine" for t in r["battle"]["aid"]))
        wake = next(t for t in r["battle"]["aid"] if t[1] == "awake")
        wake[0] -= 1
        with self.assertRaisesRegex(ValueError, "recovery"):
            audit.check_fight(r, "square")

    def test_leader_lost_even_if_guide_cannot_return(self):
        k, _, r = self.case(9146341)
        k2, q2, alt = self.case(9146341, "salvage")
        report.guard_prefix(self.rows["square"], k2, q2, alt)
        self.assertIsNone(r["vane"])
        self.assertTrue(alt["vane"])
        self.assertEqual(alt["slots"][3][3], True)
        self.assertTrue(
            any(v[2] == "recover-cargo" for v in alt["port"]["items"][0]["custody"])
        )
        ref = self.rows["square"][(REF, *k[1:])][1]
        nets = grade.compare(grade.measure(r), grade.measure(ref))
        self.assertEqual(nets["pirates"]["score"], 100)
        self.assertIsNone(nets["day"]["score"])
        alt["battle"]["replacement"] = None
        with self.assertRaises(ValueError):
            audit.check_items(alt)

    def test_same_sample_different_goals(self):
        for m, batch in self.rows.items():
            pairs = Counter()
            for k, (_, r) in batch.items():
                if k[0] != WIZARD or k[2] != "replication" or k[4] != "clear":
                    continue
                carry = batch[(*k[:4], "recover", *k[5:])][1]
                self.assertEqual(r["opening"], carry["opening"])
                pairs[r["vane"], carry["vane"]] += 1
            self.assertEqual(
                pairs,
                Counter(
                    {
                        (True, True): 4,
                        (None, True): 19,
                        (None, False): 13,
                        (None, None): 92,
                    }
                ),
                m,
            )

    def test_original_death_history_is_not_replaced(self):
        k, q, r = self.case(12104004, "watch")
        report.guard_prefix(self.rows["square"], k, q, r)
        r["battle"]["combat"]["tape"][0][0] += 1
        with self.assertRaisesRegex(ValueError, "pre-collapse"):
            report.guard_prefix(self.rows["square"], k, q, r)

    def test_no_free_buff_or_defeat(self):
        _, q, r = self.case(9146374)
        r["battle"]["shape"]["at"] = r["travel"][0][0] + 6
        with self.assertRaisesRegex(ValueError, "transformation"):
            audit.check_start(r, q)
        _, _, r = self.case(9146374)
        r["battle"]["combat"]["victory"] = False
        with self.assertRaisesRegex(ValueError, "victory"):
            audit.check_fight(r, "square")

    def test_equal_flights_do_not_share_mutable_cells(self):
        # Get the actual decoded values without the protective copy in case().
        seen = {}
        for _, r in self.rows["square"].values():
            c = r["battle"]["combat"]
            if not c:
                continue
            flight = next((step[4] for step in c["tape"] if step[2] == "flight"), None)
            if flight is None:
                continue
            key = json.dumps(flight, sort_keys=True)
            if key not in seen:
                seen[key] = flight
                continue
            other = seen[key]
            self.assertIsNot(flight, other)
            self.assertIsNot(flight["cells"][0], other["cells"][0])
            before = other["cells"][0][0]
            try:
                flight["cells"][0][0] += 5
                self.assertEqual(other["cells"][0][0], before)
            finally:
                flight["cells"][0][0] = before
            return
        self.fail("no repeated flight")

    def test_flight_switches_whole_batch(self):
        def inspect(mode, key, row):
            audit.check_trip(row, mode)
            audit.check_fight(row, mode)

        pairs = {}
        for mode in policy.MODES:
            _, _, r = self.case(9146374, mode=mode)
            pairs[mode] = {0: r, 1: self.case(9146242, mode=mode)[2]}
        self.assertEqual(policy.choose(pairs, inspect)["primary"], "square")
        flight = next(
            t
            for t in pairs["square"][0]["battle"]["combat"]["tape"]
            if t[2] == "flight"
        )
        flight[4]["feet"] += 5
        self.assertEqual(policy.choose(pairs, inspect)["primary"], "alternating")
        pairs["alternating"][1]["travel"][0][5] -= 5
        with self.assertRaises(policy.RangeConflict):
            policy.choose(pairs, inspect)
