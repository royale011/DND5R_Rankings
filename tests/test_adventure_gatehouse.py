import copy
import unittest
from collections import Counter

from strength.adventure import expedition_timing
from strength.adventure import gatehouse_results as comparison


class Movement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = comparison.verify()
        cls.rows = comparison.core.read(comparison.OUTPUT / "extra.jsonl")

    def test_two_batches_are_not_pooled_into_the_training_openings(self):
        for mode in ["react", "hurry"]:
            by = self.r["bySample"]
            for stage in comparison.STRATEGIES:
                parts = [by[x][mode]["total"][stage] for x in ["new1", "new2"]]
                full = by["new"][mode]["total"][stage]
                self.assertEqual([a["n"] for a in parts], [64, 64])
                self.assertTrue(all(sum(a[k] for a in parts) == full[k] for k in full))
                self.assertEqual(by["development"][mode]["total"][stage]["n"], 512)
        with self.assertRaises(ValueError):
            comparison.compare([])

    def test_reaching_the_turn_is_not_withdrawing_after_entry(self):
        by = self.r["bySample"]["development"]["hurry"]["total"]
        self.assertEqual(by["signal"]["offRoad"], 10)
        self.assertEqual(by["queue"]["offRoad"], 14)
        self.assertEqual(by["queue"]["complete"], by["signal"]["complete"])
        row = next(
            x
            for x in self.rows
            if x["stage"] == "queue" and x["choice"] == "hurry" and x["seed"] == 2255031
        )
        self.assertFalse(row["clear"] or row["full"])

    def test_no_carryover_of_patient_or_score(self):
        everyone = comparison.core.read(comparison.OUTPUT / "waiting.jsonl")
        programs = comparison.json.loads(
            (comparison.OUTPUT / "programs.json").read_text()
        )
        excluded = programs["queue"]["extra"]
        bad = copy.deepcopy(everyone)
        bad[0]["prefix"] = "altered first approach"
        with self.assertRaises(ValueError):
            comparison.patients(self.rows, bad, excluded)
        parts = Counter(q["stage"] for q in everyone)
        self.assertEqual(
            parts, Counter({k: v["stops"] for k, v in self.r["patients"].items()})
        )

    def test_repeatedly_spending_a_turn_is_not_free(self):
        lookup = {(x["choice"], x["seed"], x["stage"]): x for x in self.rows}
        # A previously blocked hero can still Dash after the path clears.
        self.assertTrue(lookup["react", 2255117, "queue"]["clear"])
        self.assertTrue(lookup["react", 2255117, "selective"]["clear"])
        self.assertFalse(self.r["rankEligible"])
        for group in self.r["bounds"].values():
            for windows in group.values():
                self.assertEqual(len(windows), 4)
                self.assertTrue(
                    all(
                        0 <= comparison.F(x) <= comparison.F(y) <= 1 for x, y in windows
                    )
                )


class Timing(unittest.TestCase):
    def test_no_retroactive_sound(self):
        r = expedition_timing.verify()
        self.assertEqual(r["inputs"], 39)
        self.assertEqual(
            [q["seed"] for q in r["differences"] if q["before"] != q["after"]],
            [2467318],
        )
        self.assertFalse(r["rankEligible"])
