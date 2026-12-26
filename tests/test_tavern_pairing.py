"""No outcome-based RNG alignment. Test the actual paired panels."""

import json
import lzma
import unittest
from copy import deepcopy

from strength.adventure import tavern_pairing as late
from strength.adventure import tavern_report as early
from strength.adventure.captive_report import data


class Replay(unittest.TestCase):
    def test_occupancy(self):
        self.assertEqual(early.verify(), 3)
        self.assertEqual(late.verify(), 15)
        totals = data(late.PUBLIC / "summary.csv")
        self.assertEqual(len(totals), 12)
        for row in totals:
            n = int(row["n"])
            self.assertEqual(int(row["rescued"]), 3 * n)
            self.assertEqual(
                int(row["cardChanged"])
                + int(row["deliveredChanged"])
                + int(row["rescueChanged"]),
                0,
            )
            self.assertEqual(int(row["slotLater"]), 0)
            if row["order"] != "enter":
                self.assertEqual(int(row["success"]), 379 if n == 600 else 45)
                self.assertEqual(int(row["rally"]), n)
            if row["order"] == "now" and n == 600:
                self.assertEqual(
                    (int(row["drift"]), int(row["recovered"]), int(row["lostRally"])),
                    (150, 52, 0),
                )
            if row["order"] == "enter" and n == 600:
                self.assertEqual(int(row["savedSlot"]), 221)

    def test_no_duplicate_or_unpaid_dice(self):
        with lzma.open(late.PUBLIC / late.TAPE) as f:
            sample = json.loads(next(f))[3]
        with lzma.open(early.PUBLIC / early.TAPE) as f:
            control = json.loads(next(f))[3]
        for issue in ("shared", "fewer", "shift", "different", "advance"):
            with self.subTest(issue):
                s = deepcopy(sample)
                book = s["rollProof"][1]
                if issue == "shared":
                    next(q for q in s["order"] if q[0] == "bucket-1")[1] += 1
                elif issue == "fewer":
                    s["checks"].pop()
                elif issue == "shift":
                    book[1][2] = "ghost"
                elif issue == "different":
                    book[1][5] = 6
                else:
                    s["rollProof"][0] += 1
                with self.assertRaises(ValueError):
                    late.trace(s, control, {})

    def test_no_hidden_gain_from_extra_alternatives(self):
        groups = data(early.PUBLIC / "weighted.csv")
        self.assertTrue(groups)
        for row in groups:
            self.assertEqual(row["n"], "1")
            self.assertEqual(row["safeDiff"], "0")
