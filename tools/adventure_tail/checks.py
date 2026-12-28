"""Assert each paid history, both rulers and decisions. No local simulation cache required."""

import sys
import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path

import gate_evidence as evidence
from balances import Payment, Read, accepts, decision, pick

ROOT = (
    Path(sys.argv.pop()) if len(sys.argv) == 2 and Path(sys.argv[1]).is_dir() else evidence.PUBLIC
)


class TestBalances(unittest.TestCase):
    def test_accounting(self):
        swap = Payment(3, 4)
        x = (4, 3, 2, 3, 1)
        y = swap.restore(x)
        self.assertEqual(x, (4, 3, 2, 3, 1))
        swap.verify([4, 3, 3, 3, 1], x, y)
        self.assertEqual(Payment(4, 3).restore(y), x)
        with self.assertRaises(ValueError):
            swap.verify([3, 3, 3, 3, 1], x, y)
        with self.assertRaises(ValueError):
            swap.restore([1, 0, 2, 0])
        with self.assertRaises(ValueError):
            swap.restore([1, 0, 2, True])
        with self.assertRaises(ValueError):
            Payment(2, 2)
        with self.assertRaises(ValueError):
            swap.compare(x, 3, 4)
        with self.assertRaises(ValueError):
            accepts(object(), 1)

    def test_every_low_pool(self):
        for a, b, c in product(range(1, 5), range(1, 4), range(4)):
            for u, v in [(1, 2), (2, 1)]:
                initial = [a, b, c]
                left, right = initial.copy(), initial.copy()
                left[u - 1] -= 1
                right[v - 1] -= 1
                swap = Payment(u, v)
                swap.verify(initial, left, right)
                for minimum, high, spent in product(range(1, 5), (False, True), (False, True)):

                    def options(amounts, base=minimum, rev=high, held=spent):
                        return sorted(
                            [i for i, k in enumerate(amounts, 1) if k and i >= base and not held],
                            reverse=rev,
                        )

                    actual = (options(left) or [0])[0]
                    other = (options(right) or [0])[0]
                    self.assertEqual(pick(left, minimum, highest=high, spent=spent), actual)
                    for kind in Read:
                        self.assertEqual(
                            swap.compare(
                                left, minimum, actual, highest=high, spent=spent, kind=kind
                            ),
                            (other, accepts(kind, actual) == accepts(kind, other)),
                        )

    def test_question_matters(self):
        offer = decision("watch_signal.py", "reach")
        spend = decision("fort_units.py", "pay")
        self.assertIs(offer, Read.AVAILABLE)
        self.assertIs(spend, Read.RANK)
        self.assertIs(decision("new_policy.py", "reach"), Read.RANK)
        s = Payment(1, 2)
        self.assertEqual(s.compare([0, 1, 1], 1, 2, kind=offer), (1, True))
        self.assertEqual(s.compare([0, 1, 1], 1, 2, kind=spend), (1, False))
        self.assertEqual(s.compare([0, 1, 1], 2, 2, kind=Read.LOW_ONLY), (3, True))


class TestGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = evidence.verify(ROOT)

    def test_keep_decisions(self):
        changed = deepcopy(self.runs)
        case = next(x for x in changed["forward"]["items"] if x[1]["kind"] == "joint")
        case[1]["reason"] = "reserve"
        with self.assertRaises(ValueError):
            evidence.audit(changed)

    def test_no_unearned_slots(self):
        changed = deepcopy(self.runs)
        case = next(x for x in changed["forward"]["items"] if x[1]["kind"] == "joint")
        for run in changed.values():
            row = next(v for v in run["items"] if v[0] == case[0])
            row[2][1][2] = row[2][0][2].copy()
        with self.assertRaises(ValueError):
            evidence.audit(changed)

    def test_no_missing_control(self):
        changed = deepcopy(self.runs)
        changed["reverse"]["items"].pop(0)
        with self.assertRaises(ValueError):
            evidence.audit(changed)


if __name__ == "__main__":
    unittest.main()
