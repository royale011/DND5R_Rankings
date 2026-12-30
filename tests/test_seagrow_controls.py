"""Verify movement, ammo and pursuit under identical openings. Never impute a missing gift."""

import csv
from collections import Counter
from pathlib import Path
import unittest

from strength.adventure import seagrow_kit as kit, seagrow_limits as limits, seagrow_pursuit as pursuit
from strength.adventure.departure.routine_runner import load
from strength.adventure.live_pilot import sha
from strength.storage import ROOT

DATA = ROOT / "docs/work-notes/seagrow-20261218"


class SeagrowControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = load(limits.seagrow_check.INPUT)
        cls.bounds = load(DATA / "limits.json.gz")
        cls.gear = load(DATA / "kit.json.gz")
        cls.chase = load(DATA / "pursuit.json.gz")

    def check_report(self, name, report, recomputed):
        self.assertFalse(report["rankEligible"])
        for path, h in report["scripts"].items():
            self.assertEqual(sha((limits.HERE / path).read_bytes()), h)
        path = DATA / (name + ".csv")
        self.assertEqual(sha(path.read_bytes()), report["summary"])
        with path.open(encoding="utf-8-sig") as f:
            self.assertEqual(
                list(csv.DictReader(f)),
                [{k: "" if v is None else str(v) for k, v in r.items()} for r in recomputed],
            )

    def test_limits(self):
        data = self.bounds
        self.assertEqual(data["inputs"], sha(limits.seagrow_check.INPUT.read_bytes()))
        self.assertEqual(data["parents"], self.source["parents"])
        rows = limits.summarize(self.source, data["results"])
        self.check_report("limits", data, rows)
        self.assertEqual(sum(bool(x["prefix"]) for x in data["results"]), 210)
        self.assertEqual(
            [sum(r[k] == "gift" for r in rows) for k in ("original", "extended", "step")], [1285, 1311, 1373]
        )
        self.assertEqual(
            Counter(r["step"] for r in rows), Counter(cutoff=92, dead=330, gift=1373, exposed=2301)
        )
        self.assertEqual([sum(r[k] == "dead" for r in rows) for k in ("original", "step")], [328, 330])
        self.assertEqual(sum(r["extended"] == "gift" and r["step"] != "gift" for r in rows), 7)
        self.assertEqual(limits.status(data["results"][2766]["step"]), "dead")
        with self.assertRaises(ValueError):
            limits.summarize(self.source, data["results"][:-1])

    def test_quiver(self):
        data = self.gear
        self.assertEqual(data["prior"], sha((DATA / "limits.json.gz").read_bytes()))
        self.assertEqual(data["parents"], self.bounds["paths"]["step"])
        self.assertEqual(data["supply"], kit.supply())
        self.assertEqual(sum(x["weight"] for x in data["supply"].values()), 2)
        self.assertEqual(sum(x["cp"] for x in data["supply"].values()), 200)
        rows = kit.trials(self.source, self.bounds, data["results"])
        self.check_report("kit", data, rows)
        self.assertEqual(sum(v["dry"] for v in data["results"]), 92)
        self.assertEqual(sum(z["shots"] == 20 for z in rows), 107)
        subset = [z for z in rows if z["start"] == "cutoff"]
        self.assertEqual(len(subset), 92)
        self.assertEqual(sum(r["pursuit"] == "active" for r in subset), 29)
        self.assertTrue(all(r["shots"] == 20 and r["spare"] == "gift" for r in subset))
        self.assertTrue(all(r["advance"] for r in subset))
        tampered = list(data["results"])
        i = subset[0]["index"]
        tampered[i] = dict(tampered[i], spare=None)
        with self.assertRaises(ValueError):
            kit.trials(self.source, self.bounds, tampered)

    def test_pursuit(self):
        data = self.chase
        self.assertEqual(data["prior"], sha((DATA / "kit.json.gz").read_bytes()))
        args = self.source["results"], self.gear["results"]
        rows = pursuit.review(*args, data["results"])
        self.check_report("pursuit", data, rows)
        active = [r for r in rows if r["pursuit"] == "active"]
        self.assertEqual((len(active), len(rows)), (2048, 2052))
        self.assertEqual(sum(x["originalStall"] for x in active), 29)
        self.assertFalse(any(r["turns"] for r in rows if r["pursuit"] == "hold"))
        self.assertTrue(any(r["turns"] for r in active))
        self.assertTrue(all((r["first"] is not None) == bool(r["turns"]) for r in active))
        with self.assertRaises(ValueError):
            pursuit.review(*args, data["results"][:-1])

    def test_crossing_and_separate_rescue_cohorts(self):
        from strength.adventure import seagrow_crossing as check

        data = load(DATA / "crossing.json.gz")
        self.assertEqual(data["prior"], sha((DATA / "pursuit.json.gz").read_bytes()))
        self.assertEqual(
            data["sources"],
            {k: check.fungi_edition.RECORDS[k][2] for k in ("creature-space", "unconscious")},
        )
        rows = check.review(self.source["results"], self.chase["results"], data["results"])
        self.check_report("crossing", data, rows)
        self.assertEqual(len(rows), 2052)
        self.assertGreater(sum(r["cross"] for r in rows), 0)
        for cohort, key in [("detour", "rescueBefore"), ("cross", "rescueAfter")]:
            child = data["rescue"][cohort]
            self.assertEqual(child["ids"], [r["index"] for r in rows if r["pursuit"] == "active" and r[key]])
            m = len(child["ids"])
            self.assertGreater(m, 0)
            self.assertEqual(len(child["rows"]), 4 * m)
            self.assertEqual(
                {(r["index"], r["mode"]) for r in child["rows"]},
                {(i, mode) for i in range(m) for mode in ("stay", "return", "one-before", "exact")},
            )
            for r in child["rows"]:
                self.assertEqual(r["rescuedAt"] - r["origin"], 1800)
                self.assertTrue(r["unchangedSlots"])
                if r["mode"] == "stay":
                    self.assertEqual((r["observed"], r["received"]), (0, None))
                elif r["mode"] == "exact":
                    self.assertEqual((r["observed"], r["returned"]), (None, 64800))
                else:
                    self.assertLess(r["returned"], 64800)
                    self.assertEqual((r["observed"], r["received"]), (32.5, 64800))
                    self.assertGreater(r["tarakAt"], r["received"])
        self.assertEqual(len(data["rescue"]["detour"]["ids"]), 61)
        self.assertEqual(len(data["rescue"]["cross"]["ids"]), 60)
        main = [r for r in rows if r["pursuit"] == "active"]
        self.assertEqual(max(r["shots"] for r in main), 14)
        self.assertEqual(sum(bool(r["cross"]) for r in main), 895)
        self.assertEqual(Counter(r["after"] for r in main), Counter(gift=351, dead=178, exposed=1519))
        cases = {x["index"]: x["outcome"] for x in data["results"]}
        stranded = [cases[x["index"]] for x in main if x["after"] == "exposed"]
        self.assertEqual(sum(r["opened"] is not None for r in stranded), 1505)
        self.assertEqual(sum("fire-snake" in r["active"] for r in stranded), 1464)
        self.assertEqual(sum(x["after"] == "gift" and x["key"] == "regular" for x in main), 222)
        self.assertTrue(all(x["verified"] for x in cases.values()))
