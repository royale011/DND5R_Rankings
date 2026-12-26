import unittest
from collections import deque
from fractions import Fraction as F
from itertools import product

from strength.adventure import spire_resources as s
from strength.adventure.captive_report import data


def shortest(stock):
    # Enumerate real one-way legs independently of the shuttle template.
    # Actors can leave a passenger behind or change pilots between trips.
    queue = deque([(0, stock, 0)])
    seen = set()
    while queue:
        side, remain, n = queue.popleft()
        if side == 15:
            return n
        if (side, remain) in seen:
            continue
        seen.add((side, remain))
        for i, q in enumerate(remain):
            if not q:
                continue
            paid = remain[:i] + (q - 1,) + remain[i + 1 :]
            moved = side ^ (1 << i)
            queue.append((moved, paid, n + 1))
            for j in range(4):
                if i != j and ((side >> i) & 1) == ((side >> j) & 1):
                    queue.append((moved ^ (1 << j), paid, n + 1))
    return 0


class Ascent(unittest.TestCase):
    def test_minimum_trips(self):
        for slots in product(range(6), repeat=4):
            path = s.shuttle(slots, distance=500, calibrated=True, clear=True)
            self.assertEqual(len(path), shortest(slots), slots)
            paid = list(slots)
            upper = set()
            for captain, passenger in path:
                self.assertGreater(paid[captain], 0)
                paid[captain] -= 1
                if passenger is not None:
                    self.assertNotEqual(captain, passenger)
                    self.assertEqual(passenger in upper, captain in upper)
                    upper.symmetric_difference_update((passenger,))
                upper.symmetric_difference_update((captain,))
            if path:
                self.assertEqual(upper, set(range(4)))

    def test_prerequisites(self):
        for visible, d, free in product((False, True), (500, 501), (False, True)):
            self.assertEqual(
                bool(
                    s.shuttle((1, 1, 1, 1), distance=d, clear=free, calibrated=visible)
                ),
                visible and free and d <= 500,
            )
        self.assertRaises(
            ValueError,
            s.shuttle,
            (1, 1, 1, True),
            distance=4,
            clear=True,
            calibrated=True,
        )
        self.assertRaises(
            ValueError, s.shuttle, (2, 3, 5), distance=200, clear=True, calibrated=False
        )
        self.assertEqual(
            s.stock(
                {
                    "known": ["Dimension Door", "Fly", "Teleport"],
                    "slots": [1, 2, 3],
                    "pact": {"rank": 5, "count": 3},
                }
            ),
            (3, False, 3),
        )
        self.assertEqual(
            s.stock({"known": [], "slots": [4, 3, 3, 3, 2, 1, 1, 1], "pact": None}),
            (0, False, 0),
        )

    def test_teleport(self):
        self.assertEqual(
            s.teleport("described"), (F(27, 100), F(27, 57), F(43 * 33, 57 * 2))
        )
        self.assertEqual(s.teleport("false")[1], 0)
        self.assertEqual(s.teleport("visible")[1], F(76, 95))
        self.assertEqual(s.teleport("linked"), (1, 1, 0))
        self.assertRaises(ValueError, s.teleport, "rumor")

    def test_p5(self):
        for boss in s.BOSSES:
            remaining = s.BOSSES - {boss}
            self.assertEqual(
                s.p5(slain=remaining, arrived=True, past_guard=True, used=False),
                (False, False),
            )
            self.assertRaises(
                ValueError,
                s.p5,
                slain=remaining,
                arrived=True,
                past_guard=True,
                used=True,
            )
        self.assertRaises(
            ValueError, s.p5, slain=s.BOSSES, arrived=True, past_guard=False, used=True
        )
        self.assertEqual(
            s.p5(slain=s.BOSSES, arrived=False, past_guard=False, used=False),
            (True, False),
        )
        self.assertEqual(
            s.p5(slain=s.BOSSES, arrived=True, past_guard=True, used=True), (True, True)
        )

    def test_projection(self):
        s.run()
        rows = data(s.PUBLIC / "transport.csv.gz")
        ref = next(r for r in rows if r["identity"] == "Ref")
        self.assertAlmostEqual(float(ref["two"]), 58 / 286)
        self.assertAlmostEqual(float(ref["relay"]), 166 / 286)
        self.assertAlmostEqual(float(ref["teleport"]), 121 / 286)
        self.assertTrue(all(v["rankEligible"] == "False" for v in rows))
        self.assertEqual(sum(float(v["relayDelta"]) > 0 for v in rows), 200)
