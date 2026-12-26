"""A member can leave the fight without being dead, never count a new person twice."""

import gzip
import json
import unittest

from strength.adventure import post_report as r
from strength.adventure.captive_report import data


class Station(unittest.TestCase):
    def test_pair(self):
        self.assertEqual(r.verify(), 492)
        self.assertEqual(len(r.trial.PEOPLE), len(set(r.trial.PEOPLE)))
        self.assertEqual(len(r.trial.PEOPLE), 8)
        self.assertFalse(
            json.loads((r.PUBLIC / "evidence.json").read_bytes())["rankEligible"]
        )
        visits = data(r.PUBLIC / "members.csv")
        for q in visits:
            self.assertEqual(
                8 * int(q["visits"]),
                sum(int(q[k]) for k in ("stationSafe", "stationOpen", "stationDead")),
            )
            self.assertEqual(int(q["courtDead"]), 0)
        effects = data(r.PUBLIC / "differences.csv")
        for q in effects:
            self.assertLessEqual(int(q["minDiff"]), int(q["allDiff"]))
            self.assertGreaterEqual(int(q["maxDiff"]), int(q["allDiff"]))
            self.assertEqual(
                int(q["portion50"]) * 2, int(q["portion0"]) + int(q["portion100"])
            )
            if q["index"] == "0":
                self.assertFalse(any(int(q["portion" + str(n)]) for n in r.SHARES))
        for mode, goals in (
            ("square", [-650, 1272, 6773, 130, -16, 34]),
            ("alternating", [-482, 1769, 7264, 125, -41, 50]),
        ):
            rows = [z for z in effects if z["grid"] == mode and z["batch"] == "all"]
            self.assertEqual(
                [
                    sum(int(z[k]) for z in rows)
                    for k in (
                        "deathDiff",
                        "safetyDiff",
                        "allDiff",
                        "bothClear",
                        "clearedGuard",
                        "clearedPatrol",
                    )
                ],
                goals,
            )

    def test_personal_status(self):
        records = json.loads(gzip.decompress((r.PUBLIC / r.FILE).read_bytes()))
        _, pairs = next(r.trial.checked_rows())
        raw = pairs[0][3]
        state = records[0][1][0][2]
        t = r.check(raw, state)
        self.assertTrue(t["stationOpen"])
        both = state.copy()
        both[1] |= both[3]
        with self.assertRaises(ValueError):
            r.check(raw, both)
        unsafe = state.copy()
        unsafe[5] = 255
        with self.assertRaises(ValueError):
            r.check(raw, unsafe)
        records[0][1][0][0] += 1
        with self.assertRaises(ValueError):
            r.evaluate(records)

    def test_holdback(self):
        table = data(r.PUBLIC / "choices.csv")
        self.assertEqual(
            {int(z["portion"]): int(z["common"]) for z in table},
            {0: 0, 25: 0, 50: 5, 75: 9, 100: 17},
        )
        for z in table:
            self.assertEqual(len(set(z["members"].split())), int(z["common"]))
