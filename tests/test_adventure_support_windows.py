"""Support is only available if the right actor can act at the right time."""

import json
import unittest
from copy import deepcopy
from dataclasses import replace

from strength.adventure import grid_policy as grid
from strength.adventure import museum_lane as geometry
from strength.adventure import night_second as earlier
from strength.adventure import ruling_seat as seat
from strength.adventure import support_aisle as run
from strength.adventure import support_facts as f
from strength.adventure import support_gateproof as proof
from strength.adventure import support_report as report
from strength.adventure.captive_report import data


class Timing(unittest.TestCase):
    def test_individual_rest(self):
        self.assertEqual(f.rest(0, 3600), 3600)
        self.assertIsNone(f.rest(0, 3600, [(0, 6)]))
        self.assertIsNone(f.rest(0, 3605, [(0, 6)]))
        self.assertEqual(f.rest(0, 3606, [(0, 6)]), 3606)
        self.assertIsNone(f.rest(0, 3600, interruptions=[3599]))
        self.assertEqual(f.rest(0, 3600, interruptions=[3600]), 3600)

    def test_no_free_grant_or_refresh(self):
        w = f.Window(
            "Bardic Inspiration",
            "one",
            "three",
            100,
            "bonus",
            60,
            True,
            True,
            heard=True,
        )
        self.assertTrue(w.effective("three", 3699, failed=True))
        self.assertFalse(w.effective("three", 3700, failed=True))
        self.assertFalse(w.effective("three", 99, failed=True))
        self.assertFalse(w.effective("two", 110, failed=True))
        self.assertFalse(w.effective("three", 110))
        self.assertFalse(w.effective("three", 110, failed=True, spent=True))
        for kw in [
            dict(feet=61),
            dict(channel="main"),
            dict(heard=False),
            dict(target="one"),
            dict(source=False),
            dict(paid=False),
        ]:
            with self.subTest(kw), self.assertRaises(ValueError):
                replace(w, **kw).check()

    def test_guidance(self):
        w = f.Window(
            "Guidance",
            "cleric",
            "rogue",
            10,
            "main",
            5,
            True,
            True,
            willing=True,
            voice=True,
            gesture=True,
            path=True,
            skill="Investigation",
        )
        self.assertTrue(w.effective("rogue", 16, skill=w.skill, concentrating=True))
        self.assertTrue(w.effective("rogue", 22, skill=w.skill, concentrating=True))
        self.assertFalse(w.effective("rogue", 24, skill="Stealth", concentrating=True))
        self.assertFalse(w.effective("rogue", 70, skill=w.skill, concentrating=True))
        self.assertFalse(w.effective("rogue", 12, skill=w.skill))
        for kw in [
            dict(feet=10),
            dict(prior="Hex"),
            dict(path=False),
            dict(willing=False),
            dict(voice=False),
            dict(gesture=False),
        ]:
            with self.subTest(kw), self.assertRaises(ValueError):
                replace(w, **kw).check()
        self.assertEqual(replace(w, prior="Hex", replace=True).check(), 70)


class Door(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.roles = json.loads(
            (report.night.old.PUBLIC / "evidence.json").read_bytes()
        )["roles"]
        cls.q = seat.candidates()[0]

    def test_duct(self):
        self.assertEqual(run.check_grid(), {"primary": "square", "quarantined": {}})
        for alt in (False, True):
            for z in (False, True):
                w = run.course(z)
                self.assertEqual([e.factor for e in w[6:10]], [3, 1, 2, 2])
                self.assertEqual(w[6].to, geometry.VENT)
                self.assertNotEqual(w[6].to, run.g.VENT)
                self.assertEqual(w[6].debit(w[5].to, False, alt)[0], 15)
                self.assertEqual(w[7].debit(w[6].to, False, alt)[0], 5)

    def test_wrong_terrain_cannot_choose_winners(self):
        bad = list(run.course(False))
        bad[6] = replace(bad[6], factor=1)
        table = {m: {False: tuple(bad)} for m in grid.MODES}
        with self.assertRaises(grid.RangeConflict):
            grid.choose(table, run.audit)
        table["alternating"][False] = run.course(False)
        self.assertEqual(grid.choose(table, run.audit)["primary"], "alternating")

    def test_reactions_and_unspent_die(self):
        counts = [0, 0, 0]
        for i in range(128):
            v = earlier.trial(self.q, i, self.roles, False, climbs=64, inspire="grasp")
            if not run.boundary(v):
                continue
            x = run.support(
                self.q["seed"], i, False, v, "grasp", self.roles, run.TACTICS["working"]
            )
            self.assertFalse(x["spentV13"] and x["spent"])
            if x["spent"]:
                counts[0] += 1
            if x["initial"] and x["reached"]:
                counts[1] += 1
            if x["spot"]:
                self.assertLess(x["arrival"], x["when"])
                counts[2] += 1
            bad = deepcopy(x)
            next(z for z in bad["steps"] if z[1] == "move")[5] += 5
            with self.assertRaises((grid.RangeConflict, ValueError)):
                proof.segment(
                    self.q["seed"], i, False, "grasp", bad, run.TACTICS["working"]
                )
        self.assertTrue(all(counts))


class Rerun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = report.verify()

    def test_coverage(self):
        self.assertEqual(sum(report.COUNTS.values()), 6224)
        self.assertEqual([r[1] for r in self.manifest][:4], [150, 2048, 96, 1965])

    def test_kennel(self):
        rows = [
            r
            for r in data(report.PUBLIC / "kennel.csv")
            if r["attitude"] == "hostile"
            and r["mode"] == "square"
            and r["modeOfHelp"] == "same"
        ]
        self.assertEqual(sum(int(r["approach"]) == 5 for r in rows), 17)
        self.assertEqual(sum(int(r["paid"]) for r in rows), 23)
        self.assertEqual({r["delay"] for r in rows}, {"0", "6", "10", "11"})

    def test_mile(self):
        rows = data(report.PUBLIC / "journey.csv")
        for side in ("full", "ref"):
            for m, baseline, late in [("square", 20, 35), ("alternating", 39, 42)]:
                for stage in report.shore.CASES:
                    z = [
                        v
                        for v in rows
                        if (v["plan"], v["side"], v["mode"]) == (stage, side, m)
                    ]
                    self.assertEqual(len(z), 64)
                    self.assertEqual(
                        sum(int(v["returnGem"]) for v in z),
                        late if stage in ("mile", "shore") else baseline,
                    )
                    self.assertEqual(
                        {int(v["rested"]) for v in z},
                        {dict(tight=0, separate=3).get(stage, 4)},
                    )

    def test_barrel(self):
        rows = data(report.PUBLIC / "investigation.csv")
        self.assertTrue(all(r["delivered"] == "1" for r in rows))
        self.assertEqual(
            [
                sum(int(r["passed"]) for r in rows if r["plan"] == plan)
                for plan in report.hill.PLANS
            ],
            [8, 8, 8, 9, 10, 10],
        )
        self.assertTrue(all(r["bonus"] == "0" for r in rows if r["plan"] == "remote"))

    def test_follow_up(self):
        rows = data(report.PUBLIC / "paired.csv")
        for mode, base, aid in [("square", 363, 552), ("alternating", 319, 500)]:
            for p, n in [("none", base), ("grasp", aid)]:
                subset = [x for x in rows if (x["mode"], x["plan"]) == (mode, p)]
                self.assertEqual(sum(int(x["now"]) for x in subset), n)
                self.assertTrue(
                    all(int(x["now"]) == int(x["kept"]) + int(x["new"]) for x in subset)
                )
        old = [
            r
            for r in data(report.PUBLIC / "recheck.csv")
            if (r["plan"], r["mode"]) == ("grasp", "square")
        ]
        self.assertEqual(len(old), 67)
        self.assertEqual(sum(int(x["atEdge"]) for x in old), 49)

    def test_missing_transfer(self):
        cards = json.loads((report.night.old.PUBLIC / "evidence.json").read_bytes())[
            "roles"
        ]
        for plan, alt, q, i, s, v in report.gate.groups(cards):
            if not v["reached"]:
                continue
            req = report.gate.route(q, i, alt, plan, s, v, cards, "Wizard")
            for group, key, r in report.unpack(report.PUBLIC):
                if group != "1C":
                    continue
                if key != report.digest(["post-" + plan, 0, req]):
                    continue
                r["q"] = req
                proof.receipt(v, req, r, plan)
                r["transitions"].remove(
                    next(row for row in r["transitions"] if row[2] == "receipt")
                )
                with self.assertRaises(ValueError):
                    proof.receipt(v, req, r, plan)
                return
            break
        self.fail("no native handoff")


if __name__ == "__main__":
    unittest.main()
