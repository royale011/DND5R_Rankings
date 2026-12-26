"""Offline integrity checks for the 1A resupply and rest controls."""

import unittest
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import town_view as presentation
from strength.adventure import town_later as later
from strength.adventure import town_ledger as check
from strength.adventure import town_report as a
from strength.adventure.chapter_trials import save
from strength.adventure.replay_csv import csv_bytes


class Gates(unittest.TestCase):
    def test_no_post_rest_peeking(self):
        for name in later.PROFILES:
            self.assertEqual(later.decide({"won": False}, "deliver", name), "loss")
            self.assertEqual(later.decide({"won": True}, "deliver", name), "direct")
        pre = {"members": [{"hp": 4, "max": 8}]}
        self.assertEqual(
            later.decide({"won": True, "pre": pre}, "split", "injured"), "direct"
        )
        abilities = {"members": [{"hp": 6, "max": 10, "word": 1, "kit": 2}]}
        self.assertFalse(later.needs(abilities))
        self.assertTrue(later.conservative(abilities))
        self.assertEqual(
            later.decide({"won": True, "rested": abilities}, "split", "cautious"),
            "later",
        )

    def test_ko_hour_requires_hp_and_charge(self):
        end = [[5, False, 0, [], False, 0, 0] for _ in check.crew]
        before = [[1, False, 1, [], False, 0, 0] for _ in check.crew]
        for j in [1, 2, 3]:
            end[j][3] = [1]
            before[j][3] = [1]
        r = [
            dict(
                id=id0,
                receipt=id0,
                before=before[i],
                after=end[i],
                **{"from": i, "to": 3600 + i},
            )
            for i, id0 in enumerate(check.crew)
        ]
        t = {
            "loss": {
                "crew": before,
                "falls": list(range(4)),
                "ready": 3603,
                "recoveries": r,
            },
            "refDice": [{"scope": "rest", "at": 3600, "before": 1, "hp": 5}],
            "marks": [{"label": "recovered", "body": end}],
        }
        check.awakening(t)
        end[1][2] = 1
        with self.assertRaisesRegex(ValueError, "timer"):
            check.awakening(t)
        end[1][2] = 0
        end[2][0] = 1
        with self.assertRaisesRegex(ValueError, "timer"):
            check.awakening(t)
        end[2][0] = 5
        t["refDice"] = []
        with self.assertRaisesRegex(ValueError, "unconfirmed"):
            check.awakening(t)

    def test_price_and_shop_time(self):
        self.assertTrue(check.open_at(6 * 3600 - 600))
        self.assertFalse(check.open_at(6 * 3600 - 599))
        self.assertFalse(check.open_at(17 * 3600 - 1))
        self.assertTrue(check.open_at(17 * 3600))
        self.assertEqual(a.proof.market.prices()["Sickle"]["cp"], 100)
        with self.assertRaises(ValueError):
            a.proof.market.stance("grant")


class Village(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header = a.public()
        cls.data = a.rows("leaves")
        cls.orders = a.rows("starts")
        cls.updated = a.rows("revised")
        cls.rerun = a.rows("amendments")

    def test_reconcile(self):
        tables = a.table.report(self.data, self.orders, self.rerun, self.updated)
        with TemporaryDirectory() as d:
            for k, items in tables.items():
                save(Path(d), k, items, compress=k in a.COMPRESSED)
                self.assertEqual(
                    csv_bytes(a.file(Path(d), k)), csv_bytes(a.file(a.PUBLIC, k)), k
                )
        self.assertEqual(presentation.render(), presentation.PAGE.read_bytes())

    def test_receipts_and_safety(self):
        self.assertFalse(self.header["rankEligible"] or self.header["scoresWritten"])
        self.assertEqual(self.header["primary"], "square")
        self.assertTrue(
            all(not t["quarantined"] for t in self.header["geometry"].values())
        )
        for x in self.data:
            if x["arm"]:
                self.assertEqual(x["cargo"], "0")
                self.assertEqual(x["wakeCount"], "4")
                self.assertGreaterEqual(int(x["recoveryDice"]), 4)
                self.assertGreaterEqual(int(x["recoveryHp"]), 4)
                self.assertEqual(x["priceCp"], x["debtCp"])
                self.assertLessEqual(
                    int(x["priceCp"]), a.proof.market.stance(x["arm"])["limit"]
                )
                self.assertEqual(x["wizardGain"], "0")
                self.assertEqual(x["laterGain"], "0")
                self.assertLess(int(x["recovered"]), int(x["arrival"]))
                self.assertLess(int(x["arrival"]), int(x["news"]))
                self.assertLess(int(x["news"]), int(x["back"]))
            else:
                self.assertEqual(x["cargo"], "1")
                self.assertEqual(x["debtCp"], "0")
                self.assertLessEqual(int(x["priceCp"]), 4000)
            self.assertLess(int(x["left"]), int(x["back"]))
        for x in a.rows("summary"):
            self.assertEqual(F(x["net"]), F(x["cargoPart"]) + F(x["guidePart"]))
            self.assertEqual(F(x["net"]), F(x["full"]) - F(x["ref"]))
            self.assertTrue(F(x["low"]) <= F(x["net"]) <= F(x["high"]))
            for who in ("full", "ref"):
                self.assertEqual(
                    sum(F(x[who + "_" + k]) for k in ("village", "dead", "unknown")),
                    4 * int(x["n"]),
                )

    def test_historical_match_and_earned_recovery(self):
        self.assertEqual(sum(int(x["triggered"]) for x in self.updated), 201)
        historical = {
            (r["level"], r["grid"], r["panel"]): r
            for r in a.proof.prior.load_table("summary")
            if r["method"] == "standard"
        }
        for x in a.rows("corrections"):
            if x["order"] == "prior":
                y = historical[x["level"], x["grid"], x["panel"]]
                self.assertEqual(F(y["gap"]), F(x["before"]))
            self.assertEqual(F(x["before"]) - F(x["after"]), F(x["refChange"]))
        self.assertTrue(
            any(int(x["hdSpent"]) for x in self.rerun if x["method"] == "early")
        )
        self.assertTrue(
            any(int(x["laterGain"]) for x in self.data if x["method"] == "defer")
        )
        direct = [
            x for x in self.data if x["method"] == "resupply" and x["forced"] == "0"
        ]
        self.assertEqual(
            Counter(x["arm"] for x in direct), {x: 158 for x in a.table.AMOUNTS}
        )

    def test_complete_d4_and_do_not_count_control_twice(self):
        arms = a.table.assemble(self.data, self.orders, self.rerun, self.updated)[0]
        self.assertTrue(any(k[1] == "loss" and len(g) == 4 for k, g in arms.items()))
        extra = next(y for y in self.rerun if y["second"] == "1" and y["forced"] == "1")
        with self.assertRaisesRegex(ValueError, "partial investigation"):
            a.table.assemble(
                self.data,
                self.orders,
                [y for y in self.rerun if y is not extra],
                self.updated,
            )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            a.table.assemble(
                self.data, self.orders + [self.orders[0]], self.rerun, self.updated
            )
        changed = self.rerun + [extra]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            a.table.assemble(self.data, self.orders, changed, self.updated)


if __name__ == "__main__":
    unittest.main()
