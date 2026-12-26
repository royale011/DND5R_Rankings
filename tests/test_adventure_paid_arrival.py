import unittest

from strength.adventure import action_arrival_report as post
from strength.adventure.captive_report import data


class LaterActions(unittest.TestCase):
    def test_both_permitted_routes(self):
        self.assertEqual(post.verify(), 219)
        receipts = data(post.PUBLIC / "groups.csv")
        self.assertEqual(len(receipts), 132)
        sums = [t for t in receipts if t["arm"] == "enabled" and t["batch"] == "all"]
        for item in sums:
            self.assertEqual(
                int(item["ownChange"]) + int(item["otherChange"]),
                int(item["saved"])
                - next(
                    int(t["saved"])
                    for t in receipts
                    if t["identity"] == item["identity"]
                    and t["grid"] == item["grid"]
                    and t["batch"] == "all"
                    and t["arm"] == "control"
                ),
            )
        self.assertEqual(sum(int(t["prayer"]) for t in sums), 819)
        self.assertEqual(sum(int(t["renew"]) for t in sums), 1019)

    def test_real_arrival_only(self):
        who = "Monk/Way of the Long Death/SCAG"
        t = [
            [2, 0, 0],
            [13, 0, 0],
            True,
            60,
            1,
            [10, 0, 0],
            {"mastery": 2},
            1,
            70,
            0,
            [3, 0, 0],
        ]
        self.assertEqual(post.recover(who, t)["focusByRest"], 11)
        for j, bad in ((2, False), (4, 0), (9, 1), (10, [2, 0, 0])):
            changed = t.copy()
            changed[j] = bad
            with self.assertRaises(ValueError):
                post.recover(who, changed)

    def test_no_invented_psi(self):
        who = "Rogue/Soulknife/XPHB"
        valid = [
            [3, 0, 0],
            [3, 1, 0],
            True,
            89,
            1,
            [3, 0, 0],
            {"spentPsi": 1},
            1,
            100,
            0,
            [0, 1, 0],
        ]
        with self.assertRaises(ValueError):
            post.recover(who, valid)
        valid[0] = [0, 0, 0]
        valid[1] = [0, 1, 0]
        valid[5] = [0, 0, 0]
        self.assertEqual(post.recover(who, valid)["soulRest"], 1)
