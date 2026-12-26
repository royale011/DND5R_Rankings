import csv
import json
import unittest
from copy import deepcopy

from strength.adventure import corridor_report as report


class Approach(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.batch = report.archive.restore(report.PUBLIC, "4A")
        cls.panel = {
            report.labels(x["input"]): {**x["observation"], "request": x["input"]}
            for x in cls.batch[2]
            if x["input"]["mode"] == "square"
        }

    def test_both_clocks_and_both_grids(self):
        files = report.render(*self.batch)
        self.assertEqual(set(files), {p.name for p in report.PUBLIC.iterdir()})
        for n, b in files.items():
            self.assertEqual(
                report.sha(b), report.sha((report.PUBLIC / n).read_bytes())
            )
        v = json.loads(files["summary.json"])
        self.assertEqual(v["runs"], 3840)
        self.assertFalse(v["rankEligible"])
        self.assertEqual(v["grid"], {"primary": "square", "quarantined": {}})

    def test_joint_arrival_has_a_denominator(self):
        with (report.PUBLIC / "entry.csv").open(encoding="utf-8-sig") as stream:
            data = {
                r["activation"]: tuple(
                    int(r[k]) for k in ("openings", "compared", "party", "replacement")
                )
                for r in csv.DictReader(stream)
                if r["grid"] == "square" and r["subset"] == "outsideReach"
            }
        self.assertEqual(
            data,
            {
                "room": (64, 36, 36, 36),
                "arrival": (64, 36, 34, 35),
                "threshold": (64, 36, 28, 16),
            },
        )

    def test_equal_preconditions_different_enemy_activation(self):
        rows = [
            self.panel[68492703, False, k, "save", True, "group"]
            for k in ("room", "arrival", "threshold")
        ]
        self.assertEqual([r["dragon"]["hp"] for r in rows], [111, 39, 0])
        for r in rows[1:]:
            for key in ("begin", "edges", "end", "paid", "moves", "loc"):
                self.assertEqual(rows[0][key], r[key])
        for r in rows:
            self.assertFalse(report.audit.audit("square", (), r))

    def test_dashing_does_not_force_an_ally_to_detour(self):
        def delayed(seat, strategy):
            pairs = []
            for (n, ref, k, plan, sprint, route), r in self.panel.items():
                if (
                    ref == seat
                    and k == "threshold"
                    and plan == "save"
                    and sprint
                    and route == strategy
                ):
                    other = self.panel[n, ref, k, plan, False, route]
                    if (
                        r["edges"]
                        and other["edges"]
                        and r["edges"][-1][1] != "Svalna"
                        and other["edges"][-1][1] != "Svalna"
                    ):
                        pairs.append(r["now"] - other["now"])
            return sum(x > 0 for x in pairs), sum(x < 0 for x in pairs)

        self.assertEqual(delayed(False, "around")[0], 5)
        self.assertEqual(delayed(True, "around")[0], 2)
        self.assertEqual(delayed(False, "group"), (0, 13))
        self.assertEqual(delayed(True, "group"), (0, 37))

    def test_full_footprint_and_dash_cost(self):
        key = 68492701, False, "threshold", "save", True, "group"
        r = deepcopy(self.panel[key])
        s = next(
            e
            for e in r["events"]
            if e["kind"] == "pursuit-crossing" and e["id"] == "Svalna"
        )
        self.assertEqual(s["feet"], 10)
        s["feet"] = 5
        with self.assertRaises(report.grid.RangeConflict):
            report.audit.audit("square", key, r)
        r = deepcopy(self.panel[key])
        next(e for e in r["events"] if e["kind"] == "cunning-dash")["bonusLeft"] = True
        with self.assertRaisesRegex(ValueError, "Cunning Action"):
            report.audit.audit("square", key, r)
