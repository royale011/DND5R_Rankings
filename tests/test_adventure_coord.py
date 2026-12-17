import csv
import gzip
import json
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from strength.adventure import coord_audit as audit
from strength.adventure import coord_isolate as experiment
from strength.adventure import coord_report as report
from strength.adventure import coord_trials as trials


def table(file):
    with (report.PUBLIC / file).open(encoding="utf-8-sig") as data:
        return list(csv.DictReader(data))


def episodes(name):
    return json.loads(
        gzip.decompress((report.PUBLIC / (name + ".json.gz")).read_bytes())
    )


class Coordination(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actors = episodes("Cleric")
        cls.records = {
            tuple(k): v
            for k, v in zip(
                [k for k in trials.schedule() if k[0] == "Cleric"],
                cls.actors,
                strict=True,
            )
        }

    def example(self, order="late", plan="link"):
        return self.records["Cleric", order, plan, "51b"][0]

    def test_preparation_charges_and_inventory(self):
        b = self.example()
        audit.audit(b, {}, {})
        self.assertEqual((b["epoch"], b["begin"]["team"][0][7][-1]), (12, 0))
        for key, value in [("slot", 5), ("route", "ritual")]:
            bad = deepcopy(b)
            bad["linkCost"][key] = value
            with self.assertRaises(ValueError):
                audit.normalize(bad)
        changed = deepcopy(b)
        changed["begin"]["team"][0][7][-1] = 1
        with self.assertRaises(ValueError):
            audit.normalize(changed)
        changed = deepcopy(b)
        changed["contact"][0]["until"] = 6
        with self.assertRaises(ValueError):
            audit.normalize(changed)

    def test_no_unearned_grant_no_foreknowledge(self):
        b = self.example()
        for key, value in [("order", "passed"), ("clue", "again"), ("remaining", 2)]:
            bad = deepcopy(b)
            bad["windows"][0]["evidence"][key] = value
            with self.assertRaises(ValueError):
                audit.evidence(bad)
        bad = deepcopy(b)
        bad["reports"][0]["answer"] = "done"
        with self.assertRaises(ValueError):
            audit.evidence(bad)
        bad = deepcopy(self.example("early", "posted"))
        bad["q"]["initiative"] = list(trials.RINGS["late"])
        with self.assertRaises(ValueError):
            audit.evidence(bad)
        no_face = self.records["Cleric", "late", "clock", "name"][0]
        self.assertFalse(any(o[3] == "dagger-body" for o in no_face["orders"]))
        self.assertTrue(all(v["next"] == "act" for v in no_face["windows"]))

    def test_countered_intervention_is_not_a_slot(self):
        b = next(
            r
            for r in self.records["Cleric", "early", "signal", "51b"]
            if r["reports"][0]["answer"] == "none"
        )
        self.assertEqual(b["reports"][0]["rests"], 1)
        self.assertFalse(b["reports"][0]["remaining"])
        self.assertEqual(next(r[3] for r in b["paid"] if r[4] == "Sending"), 0)
        for key, value in [("rests", 0), ("done", True)]:
            changed = deepcopy(b)
            changed["reports"][0][key] = value
            with self.assertRaises(ValueError):
                audit.sending(changed)
        forged = deepcopy(b)
        forged["reports"][0]["recipients"] = ["warlock"]
        with self.assertRaises(ValueError):
            audit.evidence(forged)

    def test_natural_order_and_standing_plan(self):
        rows = table("contrast.csv")
        equivalent = [x for x in rows if x["from"] == "posted" and x["to"] == "link"]
        self.assertEqual(len(equivalent), 18)
        for r in equivalent:
            self.assertEqual(int(r["n"]), 128)
        witness = {
            (x["opening"], x["enemy"], x["relay"]): x for x in table("relay.csv")
        }
        self.assertEqual(len(witness), 12)
        self.assertEqual(
            [
                int(witness["early", "counter", r]["replies"])
                for r in ("share", "quiet")
            ],
            [29, 29],
        )
        self.assertEqual(
            [
                int(witness["early", "counter", r]["rushedDispel"])
                for r in ("share", "quiet")
            ],
            [29, 0],
        )
        self.assertEqual(witness["late", "counter", "quiet"]["nextCounter"], "0")
        self.assertEqual(witness["late", "hold", "quiet"]["nextCounter"], "128")

    def test_all_runs(self):
        meta = report.run()
        self.assertEqual(meta["episodes"], 18816)
        self.assertFalse(meta["rankEligible"])
        self.assertIsNone(meta["formalScore"])
        self.assertEqual(meta["starts"], 128)
        self.assertEqual(len(table("pairs.csv")), 23 * 128 * 5)
        self.assertGreater(meta["draws"]["sword"], 0)

    def test_cold_replay(self):
        main, _, extra = json.loads((report.PUBLIC / "manifest.json").read_bytes())
        with TemporaryDirectory() as folder:
            root = Path(folder) / "cold"
            actors, caller = trials.build(root)
            self.assertEqual(caller.parent.name, main["entry"])
            self.assertEqual({k: f.name for k, f in actors.items()}, main["actors"])
            for order, plan in [
                ("late", "link"),
                ("early", "posted"),
                ("between", "signal"),
            ]:
                r = self.example(order, plan)
                fresh = trials.replay(caller, actors["Cleric"], [r["q"]], 1)
                self.assertEqual(fresh, [r])
            actor = experiment.held(actors["Cleric"])
            caller = trials.LAB.base.seal(root, experiment.observer()) / "driver.mjs"
            self.assertEqual(caller.parent.name, extra["caller"])
            self.assertEqual(actor.name, extra["actors"]["hold"])
            r = episodes("supplement")[1][0]
            self.assertEqual(trials.replay(caller, actor, [r["q"]], 1), [r])
