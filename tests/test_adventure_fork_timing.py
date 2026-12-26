"""A return needs a remaining resource and a live encounter, not just a party that survived."""

import json
import lzma
import unittest
from collections import Counter
from fractions import Fraction as Q

from strength.adventure import road_landing
from strength.adventure import second_sortie as second
from strength.adventure import travel_triage as care
from strength.adventure import unreached_station as bounds
from strength.adventure import wildfire_account as account
from strength.adventure.captive_report import data


class Return(unittest.TestCase):
    def test_stops_and_intervals(self):
        self.assertEqual(bounds.run(), 93808)
        targets = Counter()
        for row in data(bounds.PUBLIC / "stops.csv"):
            if (row["batch"], row["grid"], row["arm"]) == ("all", "square", "respond"):
                targets[row["path"]] += int(row["n"])
        self.assertEqual(
            targets,
            {
                "gone": 107,
                "down": 10124,
                "withdraw": 8429,
                "halted": 157,
                "done": 158,
                "fortLoss": 198,
                "field": 4279,
            },
        )
        for row in data(bounds.PUBLIC / "status.csv"):
            self.assertTrue(
                int(row["earned"])
                <= int(row["noLateDelivery"])
                <= int(row["noReturn"])
                <= int(row["noRecovery"])
                <= int(row["deadEnd"])
                <= int(row["original"])
            )

    def test_no_absent_operator_or_revived_scroll(self):
        self.assertEqual(road_landing.verify(), 16840)
        with lzma.open(road_landing.PUBLIC / road_landing.TAPE) as f:
            seed, cases = json.loads(next(f))
        _, _, grid, _, landing = cases[0]
        with self.assertRaises(ValueError):
            road_landing.landing(grid, landing, 0, "scroll", seed, "linked")
        self.assertEqual(
            [
                road_landing.sortie_return.walk_time(k)
                for k in ("fast", "normal", "slow")
            ],
            [750, 1000, 1500],
        )

    def test_elapsed_round_and_care(self):
        self.assertEqual(care.verify(), 16840)
        collect = Counter()
        for row in data(care.PUBLIC / "care.csv"):
            if row["grid"] != "square":
                continue
            depth = int(row["depth"])
            collect[depth] += int(row["strong"])
            self.assertLessEqual(int(row["turns"]), depth * int(row["n"]))
        self.assertEqual(collect, {0: 2, 1: 342, 6: 2715})
        with self.assertRaises(ValueError):
            care.charge([1, []], [1, []], [], [])

    def test_no_unseen_fight_or_double_credit(self):
        self.assertEqual(second.verify(), 4074)
        totals = [
            x
            for x in data(second.PUBLIC / "summary.csv")
            if x["index"] == "-1" and x["knowledge"] == "once"
        ]
        for x in totals:
            self.assertEqual(int(x["n"]), int(x["replayed"]) + int(x["unconfirmed"]))
            self.assertEqual(
                int(x["knownDead"]) + int(x["pending"]) + int(x["safe"]),
                4 * int(x["replayed"]),
            )
        self.assertEqual(
            {
                x["grid"]: (int(x["extra"]), int(x["knownDead"]), int(x["distinct"]))
                for x in totals
            },
            {"square": (52, 98, 28), "alternating": (64, 136, 32)},
        )
        for x in data(second.PUBLIC / "returns.csv.gz"):
            if x["disposition"] == "resumed":
                self.assertEqual((x["battle"], x["result"]), ("active", "on"))
                self.assertLessEqual(int(x["return"]), int(x["earlierEnd"]))
                self.assertEqual(int(x["return"]), int(x["aidEnd"]) + 1)
            else:
                self.assertEqual((x["dead"], x["extra"]), ("", ""))

    def test_first_result_stands_through_treatment(self):
        self.assertEqual(account.verify(), 22880)
        rows = data(account.PUBLIC / "outcomes.csv")
        for grid in ("square", "alternating"):
            for batch in ("all", "a", "b"):
                select = {
                    x["arm"]: x
                    for x in rows
                    if (x["batch"], x["grid"], x["share"]) == (batch, grid, "common")
                }
                full = select["across"]
                base = select["base"]
                self.assertEqual(select["road"]["first"], full["first"])
                self.assertEqual(
                    Q(full["lower"]), Q(full["first"]) + 9 * Q(full["finish"])
                )
                self.assertGreater(Q(full["lower"]), Q(base["lower"]))
                self.assertGreater(Q(full["medical"]), 0)
                self.assertGreater(Q(full["fort"]), 0)
                self.assertLess(Q(full["minimum12"]), 0)
                self.assertGreater(Q(full["maximum12"]), 0)
                self.assertEqual(full["rankEligible"], "False")
