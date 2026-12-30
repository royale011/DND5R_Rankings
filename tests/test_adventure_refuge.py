"""The original cohort, conditional returns and a fresh ally have separate denominators."""

import json
import lzma
import unittest
from copy import deepcopy
from fractions import Fraction

from strength import refuge_choices as ui
from strength.adventure import (
    grid_policy,
    refuge_weight,
    rejoin,
)
from strength.adventure import refuge_check as audit
from strength.adventure import refuge_report as report
from strength.adventure.captive_report import data
from strength.adventure.validation import digest


class Refuge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = ui.payload()
        cls.samples = {}
        plans = {
            digest(q): q
            for q in report.camp.cases(rejoin.frozen())
            if q["refuge"] == "lab" and q["retry"] == 26
        }
        plans.update(
            {
                digest(q): q
                for q in report.continuation.cases()
                if q["lane"] == "square" and q["retry"] == 63 and not q["fresh"]
            }
        )
        with lzma.open(report.PUBLIC / report.TAPE) as stream:
            for line in stream:
                _, key, v = json.loads(line)
                if key in plans:
                    q = plans[key]
                    cls.samples[q.get("aid", q["lane"])] = v | {"q": q}

    def test_public_replay(self):
        self.assertEqual(report.verify(), {"primary": "square", "quarantined": {}})
        self.assertEqual(sum(n for _, _, n, _ in report.SOURCES.values()), 660)

    def test_before_alert(self):
        v = deepcopy(self.samples["square"])
        audit.patient(v)
        self.assertEqual(audit.events(v, "ward-release")[0]["point"], "area31")
        audit.events(v, "ward-haul")[-1]["cost"] = 5
        self.assertRaises(ValueError, audit.patient, v)

    def test_wrong_clock(self):
        v = deepcopy(self.samples["square"])
        audit.events(v, "ward-clock")[0]["due"] -= 6
        self.assertRaises(ValueError, audit.patient, v)

    def test_remote_healing_leak(self):
        v = deepcopy(self.samples["square"])
        v["turns"].append([14430, "cleric", "bind-wounds", "main", "wizard", None])
        self.assertRaises(ValueError, audit.patient, v)

    def test_courtyard_boundary(self):
        v = deepcopy(self.samples["square"])
        cue = next(e for e in v["fog"] if e["kind"] == "fog-save")
        self.assertNotIn("cleric", cue["positions"])
        cue["positions"]["cleric"] = [5, 0, 0]
        self.assertRaises(ValueError, audit.patient, v)

    def test_carrying(self):
        m = refuge_weight.loadout(145)
        self.assertEqual([m["full"], m["light"], m["drag"]], [24624, 22424, 24000])
        self.assertGreater(refuge_weight.loadout(165)["light"], 24000)

    def test_missing_healer(self):
        for mode in grid_policy.MODES:
            ctrl = self.db["primary"][mode + "/court/all"]
            lab = self.db["primary"][mode + "/lab/all"]
            self.assertEqual([ctrl["n"], ctrl["full"], ctrl["death"]], [64, 54, 34])
            self.assertEqual([lab["full"], lab["death"], lab["lost"]], [61, 8, 3])
            self.assertEqual(lab["open"], ctrl["open"])
            self.assertEqual(self.db["primary"][mode + "/portent/all"]["full"], 63)

    def test_power_controls(self):
        for mode in grid_policy.MODES:

            def row(c, mode=mode):
                return self.db["resources"][mode + "/" + c]

            self.assertEqual(
                (
                    row("base")["full"],
                    row("bed-rest")["full"],
                    row("bed-rest")["closed"],
                ),
                (11, 11, 11),
            )
            self.assertEqual(
                (row("no-healing")["full"], row("no-healing")["passage"]), (4, 9)
            )
            self.assertEqual(row("no-guardians")["guardians"], 0)
            self.assertEqual(row("no-gate-aid")["full"], 9)

    def test_inspection_is_not_execution(self):
        for i in (26, 41, 52):
            arrivals = [self.db["windows"][f"square/{i}/{n}"] for n in (0, 3, 4)]
            self.assertLess(arrivals[0]["relative"], 0)
            self.assertGreaterEqual(arrivals[-1]["relative"], 0)
            self.assertEqual(arrivals[0]["hp"], 0)
            self.assertEqual(arrivals[-1]["hp"], 1)

    def test_movement_fallback(self):
        pairs = {m: {26: deepcopy(self.samples[m])} for m in grid_policy.MODES}
        for m in grid_policy.MODES:
            next(e for e in pairs[m][26]["fog"] if e["kind"] == "fog-step")["feet"] = 50
            if m == "square":
                self.assertEqual(
                    grid_policy.choose(pairs, audit.route_geometry)["primary"],
                    "alternating",
                )
        self.assertRaises(
            grid_policy.RangeConflict, grid_policy.choose, pairs, audit.route_geometry
        )

    def test_not_three_independent_wins(self):
        p = {
            r["retry"]: Fraction(r["first"])
            for r in data(report.PUBLIC / "first.csv")
            if r["lane"] == "square"
        }
        self.assertEqual(p["41"], Fraction(39, 160))
        self.assertLess(p["52"], p["41"])
        for mode in grid_policy.MODES:
            for arm, count in (("away", 23), ("back", 20)):
                x = self.db["responses"][f"{mode}/turn/{arm}/extra"]
                self.assertEqual([x["n"], x["full"], x["retreated"]], [24, count, 6])

    def test_new_member_never_earns_old_credit(self):
        for x in self.db["campaign"].values():
            self.assertEqual(x["original"], 55)
            self.assertEqual(x["extended"], x["same"] + x["additional"])
            self.assertEqual(x["original"], x["same"] + x["lost"])
        for a in ("delegate", "assisted"):
            r = audit.contribution(self.samples["original"], self.samples[a])
            self.assertEqual(r["additional"], 45)
        v = deepcopy(self.samples["assisted"])
        v["external"]["slots"][2] += 1
        self.assertRaises(ValueError, audit.contribution, self.samples["original"], v)

    def test_same_moment_not_same_outcome(self):
        v = deepcopy(self.samples["delegate"])
        audit.stage(v, "at rendezvous")["at"] += 1
        self.assertRaises(ValueError, audit.contribution, self.samples["original"], v)

    def test_site(self):
        self.assertEqual(ui.PAGE.read_bytes(), ui.render())
