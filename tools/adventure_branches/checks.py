"""Fast positive and rejection tests on the receipts, independent of the local class cache."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import balance
import gates
import ledger
import review

FOLDER = Path(sys.argv.pop()) if len(sys.argv) == 2 else review.DEST


class Comparisons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = review.load(FOLDER)
        cls.rows, cls.ref = review.index(cls.data)

    def test_receipts(self):
        for k, payload in review.outputs(self.data).items():
            self.assertEqual((FOLDER / k).read_bytes(), payload)
        self.assertEqual(len(self.ref), 2728)

    def test_early_choice_no_cast(self):
        for k in ("2A", "3A"):
            found = []
            for i, r in self.rows.items():
                if r["day"] != k:
                    continue
                parent = self.ref[i, "parent", 0]
                actual = self.ref[i, "team", 0]
                if actual[1]["paid"] or parent[0] == actual[0]:
                    continue
                self.assertIn("team", parent[1]["first"])
                self.assertEqual(actual[0], self.ref[i, "orders", 0][0])
                found.append(i)
            self.assertEqual(len(found), 18 if k == "2A" else 9)

    def test_no_reusing_on_an_unrecorded_assignment(self):
        journal = deepcopy(
            next(
                r[1]
                for (i, m, d), r in self.ref.items()
                if m == "parent" and "team" in r[1]["first"]
            )
        )
        del journal["first"]["team"]
        with self.assertRaises(ValueError):
            ledger.validate(journal)

    def test_cache_key_depends_on_every_participant(self):
        data = self.data["receipts"]["2A"]["parents"]
        cache = {(i, k): [h] for i, k, h in data}
        req = [deepcopy(self.rows[i]) for i in range(len(self.rows))]
        for key in ("mode", "plan", "control"):
            before = req[96]["request"][key]
            req[96]["request"][key] = "changed"
            with self.assertRaises(ValueError):
                ledger.plan(req, "2A", "team", cache, ledger.PAIR)
            req[96]["request"][key] = before
        with self.assertRaises(ValueError):
            ledger.plan(req, "2A", "not-wired", cache, ledger.PAIR)

    def test_different_current_reaction(self):
        req = next(q["request"] for q in self.rows.values() if q["day"] == "2E")
        changed = req | {"aid": "other"}
        self.assertFalse(gates.match(req, changed, ["aid"]))
        self.assertTrue(gates.match(req, changed, ["bed"]))
        for key in ("seed", "origin", "picket", "lane", "watchRest"):
            self.assertFalse(gates.match(req, req | {key: "changed"}, []))
        with self.assertRaises(ValueError):
            gates.match(req, req, ["unbound"])

    def test_silent_change_later_in_the_day(self):
        prev = deepcopy(self.ref)
        row = next(
            r
            for (i, m, d), r in prev.items()
            if self.rows[i]["day"] == "3A" and m == "team" and not r[1]["paid"]
        )
        row[0] = "0" * 64
        with self.assertRaises(ValueError):
            review.linked(self.data, "3A", self.rows, prev)

    def test_price_and_use_same_passage_different_cost(self):
        group = [
            self.ref[i, "team", d]
            for i, q in self.rows.items()
            if q["day"] == "4C"
            for d in range(1, 13)
        ]
        self.assertEqual(len(group), 480)
        self.assertEqual(sum(r[2]["charge"] for r in group), 246)
        self.assertEqual(sum(r[2]["delivered"] == 750 for r in group), 414)
        self.assertTrue(any(r[1]["paid"] and not r[2]["charge"] for r in group))
        trial = deepcopy(next(r[1] for r in group if r[2]["charge"]))
        trial["remaining"] += 1
        with self.assertRaises(ValueError):
            ledger.validate(trial)

    def test_preserve_both_distance_rules(self):
        copy = deepcopy(self.data["2A"])
        self.assertEqual(len(copy["geometry"]), 48)
        next(iter(copy["geometry"].values()))["quarantined"]["square"] = ["moved"]
        with self.assertRaises(ValueError):
            review.reports({**self.data, "2A": copy})

    def test_last_column_not_equal_to_two_seals(self):
        cases = self.data["controls"]
        changed = deepcopy(cases["watchOrders"])
        changed["rows"][0][3].update(complete=True, passed=True, ready=True, halted=1)
        with self.assertRaises(ValueError):
            review.series(
                {"controls": {**cases, "watchOrders": changed}}, "2E", self.rows, self.ref
            )

    def test_incomplete_batch(self):
        x = deepcopy(self.data["clients"])
        x["2A"][0]["trace"].pop()
        with self.assertRaises(ValueError):
            review.timing({**self.data, "clients": x}, self.rows, self.ref)

    def test_imbalance_and_disk(self):
        self.assertEqual(balance.spread([(9, 0), (6, 1), (3, 2)], 2), [[0], [1, 2]])
        with self.assertRaises(ValueError):
            balance.spread([(0, 0)], 1)
        with patch.object(ledger.shutil, "disk_usage") as disk:
            disk.return_value.free = 316 * ledger.G - 1
            with self.assertRaises(ValueError):
                ledger.check_space(Path("/tmp"))
            disk.return_value.free = 316 * ledger.G
            with self.assertRaises(ValueError):
                ledger.check_space(Path("/tmp"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
