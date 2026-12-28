"""Verify signed historical receipts and reject ambiguous resumptions without machine caches."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import bank
import evidence
import ledger

PUBLIC = Path(sys.argv.pop()) if len(sys.argv) == 2 else evidence.PUBLIC


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = evidence.verify(PUBLIC)
        cls.rows, cls.by = evidence.truth()

    def test_both_modes_restore_past_costs(self):
        self.assertEqual(len(evidence.check_decisions(self.data, self.by)), 308)
        for key in ("paid0", "paid1"):
            edges = {i: r.get("cut") for i, t, r, s in self.data["decisions"][key]["items"]}
            self.assertEqual(len([c for c in edges.values() if not c]), 68)
            self.assertEqual(edges[393]["offset"], 2)
            self.assertEqual(edges[411]["offset"], 1)
            self.assertEqual(edges[393]["at"], 90)
        first = next(r for r in self.data["decisions"]["ordersOnly"]["items"] if r[0] == 393)
        self.assertNotIn("cut", first[2])

    def test_timeline(self):
        cases = deepcopy(self.data["decisions"])
        base = {"decisions": cases}
        target = next(r[2]["cut"] for r in cases["ordersOnly"]["items"] if r[0] == 374)
        self.assertEqual(target["at"], 3858)
        target["at"] = 138
        with self.assertRaises(ValueError):
            evidence.check_decisions(base, self.by)

    def test_cannot_drop_a_grid(self):
        rec = deepcopy(self.data["decisions"]["set1"])
        rec["items"][64] = rec["items"][0]
        with self.assertRaises(ValueError):
            evidence.positions(rec, evidence.W)

    def test_cannot_merge_visible_match(self):
        delay = deepcopy(self.data["delay"])
        receipt = delay["forward"]["items"][0][4]
        receipt.update(same=True, b=receipt["a"])
        with self.assertRaises(ValueError):
            evidence.check_paths(self.data | {"delay": delay})

    def test_prefix_identity(self):
        movement = deepcopy(self.data["movement"])
        movement["reverse"]["items"][0][2] = movement["reverse"]["items"][0][3]
        with self.assertRaises(ValueError):
            evidence.check_paths(self.data | {"movement": movement})

    def test_repeated_observation(self):
        revisit = deepcopy(self.data["revisit"])
        revisit["probes"][0][-1][1][-1]["timed"] = False
        with self.assertRaises(ValueError):
            evidence.check_paths(self.data | {"revisit": revisit})

    def test_archived_slot(self):
        proof = deepcopy(self.data["portable"]["frozen"])
        proof["items"][0][2]["offset"] = 1
        with self.assertRaises(ValueError):
            bank.check(proof, self.by)

    def test_corrupt_or_duplicate(self):
        proof = deepcopy(self.data["portable"]["frozen"])
        packet = proof["items"][0][2]["packet"]
        with self.assertRaises(ValueError):
            bank.validated(b"X" * packet["stored"], packet)
        proof["items"][-1] = proof["items"][0]
        with self.assertRaises(ValueError):
            bank.check(proof, self.by)

    def test_timing_sources(self):
        controls = deepcopy(self.data["fresh"])
        controls["d1"][0]["index"] = self.data["clients"]["d1"][0]["index"]
        with self.assertRaises(ValueError):
            evidence.check_batches(self.data | {"fresh": controls}, self.by)

    def test_cannot_collapse_the_original_choices(self):
        orders = deepcopy(self.data["orders"])
        orders[2]["pools"][0][1], orders[2]["pools"][1][1] = (
            orders[2]["pools"][1][1],
            orders[2]["pools"][0][1],
        )
        with self.assertRaises(ValueError):
            evidence.check_rest(self.data | {"orders": orders}, self.by, self.rows)

    def test_capped_patient_does_not_hide_caster(self):
        limits = deepcopy(self.data["limits"])
        limits["matchedCare"][0][3] = 0
        with self.assertRaises(ValueError):
            evidence.check_rest(self.data | {"limits": limits}, self.by, self.rows)

    def test_preserve_six_original_masses(self):
        import breadth

        cases = deepcopy(self.data["six"])
        cases["catalog"]["catalog"][0]["weight"] = 1 / 6
        with self.assertRaises(ValueError):
            breadth.check(cases, self.rows, self.by)

    def test_no_free_cast_at_the_earlier_boundary(self):
        import breadth

        cases = deepcopy(self.data["six"])
        example = next(x for x in cases["shared"]["items"] if x[3] is None)
        example[3] = {"offset": 0, "before": 1, "at": 66}
        with self.assertRaises(ValueError):
            breadth.check(cases, self.rows, self.by)

    def test_ruler_change_must_fork(self):
        import breadth

        cases = deepcopy(self.data["six"])
        audit = cases["paired"]["items"][0][3]
        audit.update(changed=True, separate=False)
        with self.assertRaises(ValueError):
            breadth.check(cases, self.rows, self.by)

    def test_disk_reserve(self):
        from shutil import disk_usage

        short = disk_usage(Path.home())._replace(free=316 * ledger.G)
        with (
            patch.object(ledger.shutil, "disk_usage", return_value=short),
            self.assertRaisesRegex(ValueError, "preserve user disk"),
        ):
            ledger.check_space(Path.home(), 1)


if __name__ == "__main__":
    unittest.main()
