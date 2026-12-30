"""Runtime evidence must not grant any role a score."""

import gzip
import json
import unittest
from copy import deepcopy

from strength.adventure import capacity_report as cap
from strength.adventure import capacity_shelves as book
from strength.adventure.captive_report import data


class Work(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.audit = json.loads((cap.PUBLIC / "audit.json").read_bytes())
        cls.tape = json.loads(
            gzip.decompress((cap.PUBLIC / "timing.json.gz").read_bytes())
        )
        cls.probes = cap.checked(cls.tape, cls.audit)

    def test_population(self):
        proof = cap.verify()
        self.assertFalse(proof["rankEligible"])
        self.assertEqual(proof["events"], 1143343)
        rows = data(cap.PUBLIC / "tasks.csv")
        self.assertEqual(sum(int(v["profiles"]) for v in rows), 173323)
        self.assertEqual(sum(int(v["routes"]) for v in rows), 29479)
        self.assertEqual(len(rows), 53)
        self.assertTrue(all(r["rankEligible"] == "False" for r in rows))
        self.assertEqual(
            [(r["day"], r["conditions"]) for r in rows if r["conditions"] != "1"],
            [("3A", "2")],
        )
        for team, own, reserve in (
            ("assigned", 202174544, 34349744),
            ("expanded", 21644294268, 2895948436),
        ):
            self.assertEqual(sum(int(r["profiles"]) * int(r[team]) for r in rows), own)
            self.assertEqual(
                sum(int(r["routes"]) * int(r[team]) for r in rows), reserve
            )

    def test_multiple_forms_do_not_grant_an_extra_start(self):
        one = (0.875, ({"hp": 1}, {"hp": 2}, {"hp": 3}))
        two = (0.125, ({"hp": 4},))
        count, stamp, n, extra = book.families([one, two])
        self.assertEqual((count, n, extra), (2, 1, 2))
        self.assertNotEqual(
            book.families([(two[0], one[1]), (one[0], two[1])])[1], stamp
        )
        self.assertEqual(
            book.families([one, (0.0625, two[1]), (0.0625, two[1])])[1], stamp
        )
        for broken in [[one], [one, (0.125, ())], []]:
            with self.assertRaises(ValueError):
                book.families(broken)

    def test_extra_shelves(self):
        table = data(cap.PUBLIC / "shelves.csv")
        self.assertEqual(len(table), 320)
        root = [q for q in table if q["window"] == q["stock"] == "0"]
        self.assertEqual(sum(int(t["related"]) for t in root), 580)
        self.assertEqual(sum(int(t["same"]) for t in root), 64309)
        self.assertTrue(
            all(int(t["profiles"]) >= int(t["same"]) + int(t["related"]) for t in table)
        )
        self.assertTrue(any(int(t["multiFamily"]) > 0 for t in table))
        self.assertEqual(
            sum(int(r["routes"]) for r in data(cap.PUBLIC / "public.csv")),
            29479 + 53 * 29,
        )
        conditions = data(cap.PUBLIC / "conditions.csv")
        self.assertEqual(len(conditions), 64)
        plans = data(cap.PUBLIC / "plans.csv")
        values = [
            t
            for t in plans
            if t["reference"] == "perMenu"
            and t["windowsShare"] == "1"
            and t["proxy"] == "typical"
        ]
        self.assertEqual(
            [
                {k: v for k, v in row.items() if k not in ("stock", "window")}
                for row in conditions
                if row["stock"] == row["window"] == "0"
            ],
            values,
        )

    def test_two_waves(self):
        wave = deepcopy(self.tape["native"]["win8"]["3A"])
        self.assertEqual(len(wave["items"]), 16)
        self.assertEqual(cap.rates(wave)[0], 16)
        wave["items"][8]["cpu"] = wave["items"][9]["cpu"]
        with self.assertRaises(ValueError):
            cap.rates(wave)

    def test_three_reference_rules(self):
        self.assertEqual(
            cap.volumes(12, 4, 9),
            {"own": 108, "perStart": 9, "perMenu": 36, "noSharing": 108},
        )
        for invalid in [(True, 1, 3), (1, 3, 5), (1, 1, 0)]:
            with self.assertRaises(ValueError):
                cap.volumes(*invalid)

    def test_distinct_jobs(self):
        row = deepcopy(self.tape["native"]["linux16"]["3A"])
        row["items"][0]["cpu"] = row["items"][1]["cpu"]
        with self.assertRaises(ValueError):
            cap.rates(row)

    def test_scope(self):
        rows = data(cap.PUBLIC / "plans.csv")
        self.assertEqual(len(rows), 108)
        for r in rows:
            self.assertEqual(r["rankEligible"], "False")
            self.assertAlmostEqual(
                sum(float(r[f"tier{i}"]) for i in range(1, 5)),
                float(r["days"]),
                delta=0.0003,
            )

        def typical(team, pc, pace, ref="perMenu"):
            return next(
                float(r["days"])
                for r in rows
                if (r["team"], r["windowsShare"], r["pace"], r["reference"], r["proxy"])
                == (team, str(pc), pace, ref, "typical")
            )

        self.assertLess(typical("assigned", 1, "busy"), typical("assigned", 1, "wave"))
        self.assertLess(
            typical("assigned", 1, "busy"), typical("assigned", 0.5, "busy")
        )
        self.assertLess(
            typical("assigned", 0.5, "busy"), typical("assigned", 0, "busy")
        )
        self.assertLess(
            typical("assigned", 1, "busy", "perStart"), typical("assigned", 1, "busy")
        )
        self.assertLess(
            typical("assigned", 1, "busy"), typical("assigned", 1, "busy", "noSharing")
        )
        self.assertLess(typical("assigned", 1, "busy"), typical("expanded", 1, "busy"))

    def test_mismatches(self):
        bad = deepcopy(self.tape)
        bad["native"]["win8"]["3A"]["items"][0]["result"] = "0" * 64
        with self.assertRaises(ValueError):
            cap.checked(bad, self.audit)
        bad = deepcopy(self.audit)
        bad["rows"].pop()
        with self.assertRaises(ValueError):
            cap.checked(self.tape, bad)
        bad = deepcopy(self.tape)
        bad["native"]["linux16"]["2C"]["items"][0]["count"] = 3
        with self.assertRaises(ValueError):
            cap.checked(bad, self.audit)
        bad = deepcopy(self.tape["station"])
        bad["runs"] += 1
        with self.assertRaises(ValueError):
            cap.continuation(bad)

    def test_no_lost_work_in_mean(self):
        row = {
            "cores": 2,
            "seconds": 4,
            "items": [
                {"cpu": i, "count": n, "result": "a" * 64, "seconds": d}
                for i, n, d in ((0, 1, 2), (2, 9, 4))
            ],
        }
        self.assertEqual(cap.rates(row), (10, 20 / 6, 2.5))
