import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import grid_policy as grid
from strength.adventure import margin_report
from strength.adventure import margin_review as registry
from strength.adventure import outpost_audit as audit
from strength.adventure import outpost_dash as dash
from strength.adventure import outpost_deadline as later
from strength.adventure import outpost_entry as gate
from strength.adventure import outpost_escort as escort
from strength.adventure import outpost_fire as fire
from strength.adventure import outpost_odds as odds
from strength.adventure import outpost_relief as relief
from strength.adventure import outpost_report as report
from strength.adventure import outpost_review as review
from strength.adventure import outpost_score as scoring
from strength.adventure import outpost_trials as field


def read(name):
    return json.loads(
        gzip.decompress((report.PUBLIC / (name + ".json.gz")).read_bytes())
    )


def csv_data(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class WorkshopPost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = json.loads((report.PUBLIC / "manifest.json").read_bytes())
        cls.original = {
            k: v
            for k, v in zip(
                [k for k in report.labels() if k[1][0] == "Cleric"],
                read("Cleric"),
                strict=True,
            )
        }

    def team(self, arm="normal"):
        return self.original["all", ("Cleric", "late", arm, "clock")][0]

    def chamber(self, plan):
        return (
            self.original["after", ("Cleric",)][0]
            if plan == "after"
            else self.original["entry", ("Cleric", plan)][0]
        )

    def test_complete_archive(self):
        s = report.run()
        self.assertIs(s["rankEligible"], False)
        self.assertIsNone(s["formalScore"])
        self.assertEqual(s["executions"], 8960)
        self.assertEqual(s["admission"]["entered"], 7936)
        self.assertEqual((s["dash"], s["followup"], s["skulls"]), (48, 96, 768))
        self.assertEqual(s["ruler"], {"primary": "square", "quarantined": {}})

    def test_hidden_does_not_grant_a_solved_vault(self):
        original = self.team()
        self.assertTrue(audit.prepare(original))
        self.assertEqual(original["prefix"]["search"][2]["modifier"], 14)
        self.assertTrue(all(r["total"] >= 24 for r in original["prefix"]["search"]))
        self.assertFalse(self.team("name")["prefix"]["known"])
        self.assertFalse(
            any(o[3] == "dagger-body" for o in self.team("name")["orders"])
        )
        self.assertEqual(self.team("blind")["prefix"]["reason"], "guards-unseen")
        self.assertEqual(self.team("noise")["prefix"]["reason"], "alert")
        for arm in ("noise", "blind", "brief", "evasive"):
            r = self.team(arm)
            self.assertEqual(scoring.masks(r), ("???",) * 3)
            self.assertFalse(audit.prepare(r))
        for key, slot, attribute, value in [
            ("shots", 0, "raw", -1),
            ("shots", 0, "arrows", 20),
            ("hide", 0, "total", 24),
            ("search", 0, "found", True),
            ("search", 2, "floor", 1),
            ("actions", 2, None, "free"),
        ]:
            changed = deepcopy(original)
            changed["prefix"][key][slot][attribute or 3] = value
            with self.assertRaises((ValueError, StopIteration)):
                audit.prepare(changed)
        changed = deepcopy(original)
        changed["begin"]["team"][2][7][-1] += 1
        with self.assertRaises(ValueError):
            audit.prepare(changed)

    def test_adaptation_has_an_action_cost(self):
        normal = self.team("web")
        self.assertEqual(sum(x[-1] == "Web" for x in normal["prepaid"]), 1)
        self.assertEqual(normal["prefix"]["web"]["dc"], 19)
        self.assertTrue(normal["prefix"]["shots"][0]["dodge"])
        blocked = deepcopy(normal)
        blocked["prefix"]["web"]["turns"][0]["struggle"] = 100
        with self.assertRaises(ValueError):
            audit.prepare(blocked)
        self.assertEqual(odds.clear(0, "dodge"), 0)
        self.assertGreater(odds.clear(0, "web"), 0.99)
        self.assertLess(odds.clear(5, "block"), odds.clear(0, "block"))
        self.assertEqual(sum(odds.shot(2, False).values()), 1)

    def test_opening_is_paid_and_early_state_is_identical(self):
        a, b = self.chamber("two"), self.chamber("after")
        audit.same_prefix(a, b)
        self.assertEqual(
            [a["withdrawal"]["deadline"], b["withdrawal"]["deadline"]], [30, 42]
        )
        for case in [a, b]:
            events = [r for r in case["effects"] if r["type"] == "threshold"]
            self.assertEqual([r["used"] for r in events], [10] * 3)
            self.assertEqual([r["round"] for r in events], [2] * 3)
            audit.threshold(case)
        corrupted = deepcopy(b)
        next(r for r in corrupted["effects"] if r["type"] == "vessel-test")[
            "damage"
        ] += 1
        with self.assertRaises(ValueError):
            audit.same_prefix(a, corrupted)
        changed = deepcopy(a)
        next(r for r in changed["effects"] if r["type"] == "threshold")["used"] = 0
        with self.assertRaises(ValueError):
            audit.threshold(changed)

    def test_separate_safe_exits_and_late_group(self):
        cases = self.original["entry", ("Cleric", "two")]
        x = next(
            b
            for b in cases
            if scoring.masks(b)[:2] == ("YYY", "Y-Y") and b["post"]["completed"]
        )
        self.assertEqual(x["sites"]["rogue"], "11a")
        self.assertGreaterEqual(x["post"]["meeting"] - x["epoch"], 30)
        self.assertEqual(scoring.bounds(scoring.masks(x)[0]), (200, 200))
        self.assertEqual(scoring.bounds(scoring.masks(x)[1]), (115, 115))
        b = deepcopy(x)
        b["final"][0][7][3] += 1
        with self.assertRaises(ValueError):
            audit.followup(b)
        self.assertIn(
            "?",
            next(
                scoring.masks(b)[0]
                for b in cases
                if b["goal"]["mageFree"] and b["withdrawal"]["all"]
            ),
        )

    def test_range_conflict_retains_the_entire_other_arm(self):
        cases = self.original["entry", ("Cleric", "one")]
        groups = {
            mode: {r["q"]["seed"]: deepcopy(r) for r in cases if r["q"]["grid"] == mode}
            for mode in grid.MODES
        }
        for mode in grid.MODES:
            record = next(
                b
                for b in groups[mode].values()
                if any(
                    e["type"] == "aid-route" and e["id"] == "rogue"
                    for e in b["effects"]
                )
            )
            next(
                e
                for e in record["effects"]
                if e["type"] == "aid-route" and e["id"] == "rogue"
            )["spent"] += 5
            if mode == "square":
                self.assertEqual(
                    grid.choose(groups, audit.geometry)["primary"], "alternating"
                )
            else:
                with self.assertRaises(grid.RangeConflict):
                    grid.choose(groups, audit.geometry)
        self.assertEqual(len(groups["alternating"]), 64)

    def test_reactions_and_payment_do_not_overwrite_the_baseline(self):
        d, h = review.watch_revisions(read("probes"))
        self.assertEqual(len(d), 48)
        self.assertEqual(len(h), 40)
        base = next(
            r
            for r in self.original["entry", ("Cleric", "one")]
            if r["q"]["grid"] == "alternating" and r["q"]["seed"] == 49133027
        )
        attempt = d[review.key("entry", "Cleric-one", base)]
        row = review.attempt(base, attempt)
        self.assertEqual(row[1], "passage-11c")
        self.assertEqual(row[5], "11c")
        changed = deepcopy(attempt)
        changed["begin"]["team"][0][2] -= 1
        with self.assertRaises(ValueError):
            review.attempt(base, changed)
        records = csv_data("relief")
        self.assertTrue(
            all(
                r["patientReached"] == "1" and r["met"] == "1"
                for r in records
                if r["history"] == "escort"
            )
        )
        self.assertEqual(len([r for r in records if r["history"] == "escort"]), 16)
        self.assertEqual(
            len(
                [
                    r
                    for r in records
                    if r["history"] == "available"
                    and r["pact"] == "1"
                    and r["met"] == "1"
                ]
            ),
            20,
        )

    def test_fire_screen(self):
        index, days = read("skulls")
        self.assertEqual(
            review.check_fire(index, days), (report.PUBLIC / "fire.csv").read_bytes()
        )
        b = days[0][0]
        reply = next(e["reply"] for e in b["log"] if e["reply"])
        reply["rolls"][0] += 1
        with self.assertRaises(ValueError):
            review.fire(b["q"], b, {})

    def test_interval_reversals_are_not_forced(self):
        self.assertEqual(registry.bounded("Y?-"), (85, 170))
        with self.assertRaises(ValueError):
            registry.mask("Y?-")
        with gzip.open(
            margin_report.PUBLIC / "comparisons.csv.gz", "rt", encoding="utf-8-sig"
        ) as f:
            results = [
                r
                for r in csv.DictReader(f)
                if r["source"] == "outpost/pairs"
                and r["subject"] == "Cleric"
                and r["measure"] == "local"
                and r["grid"] == "square"
                and r["axis"] == "timer"
            ]
        self.assertEqual(len(results), 2)
        self.assertTrue(
            all((r["before"], r["after"]) == ("first", "breach") for r in results)
        )
        self.assertEqual(
            {r["panel"]: r["direction"] for r in results},
            {"1": "opposite-up", "2": "open"},
        )

    def test_cold_chain(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "replay"
            parties, driver = field.build(root)
            self.assertEqual(
                {w: p.name for w, p in parties.items()}, self.src[0]["versions"]
            )
            self.assertEqual(driver.parent.name, self.src[0]["driver"])
            c = parties["Cleric"]

            def rerun(observation, folder, program):
                sample = field.execute(program, folder, [observation["q"]], 1)
                self.assertEqual(sample, [observation])

            for plan in ("normal", "web", "brief"):
                rerun(self.team(plan), c, driver)
            opened = gate.actor(c)
            program = gate.LAB.base.seal(root, gate.driver()) / "driver.mjs"
            self.assertEqual(opened.name, self.src[2]["actors"]["Cleric"])
            rerun(self.chamber("one"), opened, program)
            delayed = later.actor(opened)
            program = gate.LAB.base.seal(root, later.driver()) / "driver.mjs"
            rerun(self.chamber("after"), delayed, program)
            first = read("skulls")[1][0][0]
            rerun(
                first,
                fire.actor(c),
                gate.LAB.base.seal(root, fire.driver()) / "driver.mjs",
            )
            probes, patients = review.watch_revisions(read("probes"))
            attempt = next(
                b for (tag, name, *_), b in probes.items() if name == "Cleric-now"
            )
            rerun(
                attempt,
                dash.actor(opened),
                gate.LAB.base.seal(root, dash.driver()) / "driver.mjs",
            )
            cases = next(
                v
                for (_, name, *_), v in patients.items()
                if name == "Fighter-inside" and "escort" in v
            )
            fighter = gate.actor(parties["Fighter"])
            for k in ("spent", "available"):
                rerun(
                    cases[k],
                    relief.edition(fighter, k),
                    gate.LAB.base.seal(root, gate.driver()) / "driver.mjs",
                )
            rerun(
                cases["escort"],
                escort.edition(fighter),
                gate.LAB.base.seal(root, gate.driver()) / "driver.mjs",
            )
