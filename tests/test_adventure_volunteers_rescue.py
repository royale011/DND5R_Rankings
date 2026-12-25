"""Beyond the encounter: standing orders, personal willingness, watch and handoff."""

import json
import lzma
import unittest
from collections import Counter

from strength import volunteer_choices
from strength.adventure import volunteer_rescue_check as check
from strength.adventure.captive_report import data


class Rescue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = data(check.PUBLIC / "rescue.csv")
        cls.stand = data(check.PUBLIC / "standing.csv")
        cls.changes = data(check.PUBLIC / "transitions.csv")

    def test_all_paired(self):
        self.assertEqual(check.verify(), 246)
        self.assertEqual(len(self.rows), len(self.stand))
        for r, s in zip(self.rows, self.stand, strict=True):
            self.assertEqual(
                [r[i] for i in ("grid", "batch", "index")],
                [s[i] for i in ("grid", "batch", "index")],
            )
            self.assertEqual(int(r["viaSlot"]) + int(r["viaScroll"]), int(r["trip"]))
            self.assertEqual(s["trip"], "0")
            self.assertEqual(int(r["selfSafe"]) + int(r["friends"]), int(r["saved"]))
            self.assertEqual(
                int(r["roadDead"]) + int(r["roadOpen"]) + int(r["first"]),
                3 * int(r["count"]),
            )

    def test_willing_passengers(self):
        with lzma.open(check.PUBLIC / check.TAPE) as f:
            _, entries, _, _ = json.loads(next(f))
        x = next(entry for _, _, entry in entries if entry[0][2] and not entry[1])
        obs = check.audit(x, 0)
        self.assertGreater(obs["passengers"], 0)
        self.assertEqual(obs["finish"], 0)
        x[0][11] = [e for e in x[0][11] if e[3] != "reply"]
        with self.assertRaisesRegex(ValueError, "consent"):
            check.audit(x, 0)

    def test_historical_witnesses_do_not_create_rolls(self):
        with lzma.open(check.PUBLIC / check.TAPE) as f:
            for seed, rescue, _, proof in map(json.loads, f):
                if seed == 3620410110:
                    d = next(
                        x
                        for method, i, mode, x in proof
                        if method == "respond" and i == 35 and mode == "square"
                    )
                    break
            else:
                self.fail("missing garrison case")
        self.assertEqual((d["known"], d["now"]), (0, 1))
        self.assertTrue(d["watch"])
        self.assertEqual(d["changed"][2][2]["wait"]["deliveredBy"], 2)
        for a in d["watch"]:
            self.assertGreater(a["remaining"], a["watch"])
            self.assertGreater(a["observers"], 0)
        d["watch"][0]["observers"] = 0
        with self.assertRaisesRegex(ValueError, "shelter"):
            prior = next(
                a
                for j, (_, g, a) in enumerate(rescue)
                if j // 2 == 35 and g == "square"
            )
            check.apply_guard(Counter(), prior, {"slot": d}, "slot")

    def test_person_preserved(self):
        combined = [
            x
            for x in self.changes
            if x["grid"] == "square" and x["index"] == "-1" and x["batch"] == "all"
        ]
        self.assertEqual(sum(int(x["n"]) for x in combined), 40 * 572)
        self.assertEqual(
            {x["group"] for x in combined}, {"lift", "leave", "ask", "other"}
        )
        for row in combined:
            n = Counter(
                {
                    k: int(v)
                    for k, v in row.items()
                    if k not in ("batch", "group", "grid")
                }
            )
            self.assertEqual(n["after"] - n["before"], n["gained"] - n["lost"])
            self.assertEqual(n["lost"], n["nowDead"] + n["nowOpen"])
            self.assertEqual(n["gained"], n["wasDead"] + n["wasOpen"])
            self.assertEqual(
                n["afterSafe"] - n["beforeSafe"], n["heroNet"] + n["otherNet"]
            )
        self.assertEqual(len(volunteer_choices.payload()["over"]), 492)
