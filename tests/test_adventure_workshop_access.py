import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import escape_map as lanes
from strength.adventure import escape_report as report
from strength.adventure import escape_turn, grid_policy, workshop_scout


class WorkshopAccess(unittest.TestCase):
    def test_all_episodes(self):
        index = report.run()
        self.assertFalse(index["rankEligible"])
        self.assertEqual(index["executions"], 4608)
        self.assertEqual(index["probes"], 66)
        self.assertEqual(index["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(index["totals"]["earlier"], 4512)
        self.assertEqual(index["totals"]["differentTask"], 0)
        self.assertEqual(index["totals"]["differentLife"], 0)

    def test_lantern_and_sight(self):
        person = {"mod": 14, "floor": 10, "adv": False}
        self.assertEqual(report.inspection(person, "bright"), [24, 1, 400, 400])
        self.assertEqual(report.inspection(person, "dim"), [19, 0, 400, 400])
        self.assertEqual(report.inspection(person, "dark"), ["", "", 0, 0])
        self.assertEqual(
            report.inspection({**person, "floor": 1}, "dim"), [19, 0, 225, 400]
        )
        with self.assertRaises(ValueError):
            report.inspection(person, "not a condition")

    def test_resource_contention(self):
        p = json.loads((report.PUBLIC / "probe.json").read_bytes())
        data = report.audit_scout(p)
        rows = list(
            csv.DictReader(data["casting.csv"].decode("utf-8-sig").splitlines())
        )
        self.assertEqual(
            sum(
                int(r["permitted"])
                for r in rows
                if r["action"] == "prior-link+border" and r["requested"] == "9"
            ),
            0,
        )
        self.assertEqual(
            sum(
                int(r["permitted"])
                for r in rows
                if r["action"] == "prior-link+border" and r["requested"] == "8"
            ),
            6,
        )
        self.assertFalse(any(int(r["arrivedVerified"]) for r in rows))
        p[0][2][0]["end"][0][6] += 1
        with self.assertRaises(ValueError):
            report.audit_scout(p)

    def test_two_grids_and_door_budget(self):
        for mode in grid_policy.MODES:
            for y in lanes.DOORS:
                for spot in lanes.STARTS:
                    route, feet, doors = lanes.search(mode, spot, y, "11a")
                    self.assertEqual(doors, 3)
                    self.assertLessEqual(feet, 60)
                    self.assertEqual(
                        len(lanes.duration(route, mode, y, False, "dash")), 1
                    )
                    self.assertEqual(
                        len(lanes.duration(route, mode, y, True, "dash")), 2
                    )
                    route, feet, doors = lanes.search(mode, spot, y, "rally")
                    self.assertGreater(feet, 150)
                    self.assertEqual(doors, 7)
                    self.assertEqual(
                        len(lanes.duration(route, mode, y, False, "dash")), 3
                    )
                    self.assertEqual(
                        len(lanes.duration(route, mode, y, True, "sprint")), 3
                    )
                    damaged = lanes.duration(route, mode, y, False, "dash")
                    damaged[0][1] += 5
                    with self.assertRaises(grid_policy.RangeConflict):
                        lanes.review(
                            mode,
                            (y, spot, "rally", False, "dash"),
                            (route, feet, doors, damaged),
                        )

    def test_cold_payment_and_cunning_action(self):
        with TemporaryDirectory() as d:
            folder = Path(d) / "scene"
            actors, _ = workshop_scout.sim.build(folder)
            workshop_scout.trial(folder, actors)
            self.assertEqual(
                (folder / "probe.json").read_bytes(),
                (report.PUBLIC / "probe.json").read_bytes(),
            )
            parent = escape_turn.child(actors["Cleric"])
            runner = (
                escape_turn.LAB.base.seal(folder, escape_turn.driver()) / "driver.mjs"
            )
            index = json.loads((report.PUBLIC / "complete.json").read_bytes())
            self.assertEqual(
                (parent.name, runner.parent.name),
                (index["actors"]["Cleric"], index["driver"]),
            )
            samples = json.loads(
                gzip.decompress((report.PUBLIC / "Cleric.json.gz").read_bytes())
            )[0]
            sample = next(
                b for b in samples if any(o[3] == "cunning-dash" for o in b["orders"])
            )
            self.assertEqual(
                workshop_scout.sim.replay(runner, parent, [sample["q"]], 1), [sample]
            )
            report.adapt(sample)
            bad = deepcopy(sample)
            next(e for e in bad["effects"] if e["type"] == "cunning-dash")[
                "remaining"
            ] = True
            with self.assertRaises(ValueError):
                report.adapt(bad)
