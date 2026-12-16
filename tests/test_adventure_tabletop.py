"""A shared starting position does not mean shared information or identical payment."""

import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import table_preview
from strength.adventure import grid_policy as grid
from strength.adventure import tabletop_cover as cover
from strength.adventure import tabletop_report as review
from strength.adventure.live_pilot import sha


def read(name):
    with (review.PUBLIC / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


class Tabletop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = read("paired.csv")
        cls.episodes = read("contacts.csv")

    def test_complete_recovery(self):
        s = review.verify()
        self.assertEqual((s["episodes"], s["noChange"], s["paired"]), (2951, 36, 23040))
        self.assertEqual(s["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(s["rankEligible"])
        self.assertEqual(len(s["styles"]), 6)
        self.assertEqual(
            s["covered"], [["square", "fixed", "Ref", "owl", 356412016, "standard"]]
        )

    def test_high_perch(self):
        observers = [[160, 90, 0], [165, 90, 0]]
        self.assertEqual(cover.evidence("square", [100, 50, 40], observers, 10), [])
        self.assertEqual(len(cover.evidence("square", [100, 50, 25], observers, 10)), 2)
        self.assertFalse(cover.screened([135, 50, 40]))
        self.assertTrue(cover.screened([130, 50, 30]))
        with self.assertRaises(grid.RangeConflict):
            cover.evidence("square", [40, 50, 5], observers, 10)

    def test_alerts_are_not_coordinates(self):
        case = [
            r
            for r in self.episodes
            if r["grid"] == "square"
            and r["plan"] == "survey"
            and r["team"] == "fixed"
            and r["seed"] == "326412024"
            and r["seat"] == "Druid"
        ]
        by = {r["style"]: r for r in case}
        q = by["standard"]
        self.assertEqual(
            (q["heardFeet"], q["pathFeet"], q["sent"], q["notice"]),
            ("450", "360", "0", "alarm"),
        )
        self.assertEqual(int(q["oldDue"]) - int(q["ordered"]), 222)
        self.assertEqual(by["silent"]["ordered"], q["oldDue"])
        self.assertEqual(
            (q["sawFrom"], q["where"], q["paid"], q["installed"]),
            ("65", "60", "4", "0"),
        )
        self.assertEqual(by["private"]["where"], "")
        self.assertEqual(by["private"]["paid"], "0")
        self.assertEqual(by["standard"]["ordered"], by["private"]["ordered"])

    def test_paired_scenarios(self):
        changes = set()
        for r in self.pairs:
            self.assertEqual(int(r["own"]) - int(r["reference"]), int(r["net"]))
            self.assertEqual(
                r["scope"], "first" if r["team"] == "mixed" else "installed"
            )
            if int(r["shift"]):
                changes.add((r["style"], r["seed"]))
        self.assertEqual(changes, {("extended", "326412018")})
        self.assertTrue(
            any(r["different"] == "1" and r["style"] == "open" for r in self.pairs)
        )

    def test_panel_is_separate(self):
        data = table_preview.dataset()
        self.assertEqual(len(data["groups"]), 32)
        self.assertTrue(
            all(
                sorted(g) == sorted(table_preview.PROFILES)
                for g in data["groups"].values()
            )
        )
        a = data["groups"]["square/prior/fixed/druid/direct"]
        self.assertEqual([a[t]["own"] for t in ("standard", "extended")], [8, 7])
        self.assertEqual([a[t]["died"] for t in ("standard", "private")], [1, 2])
        for x in data["groups"].values():
            for v in x.values():
                self.assertEqual(v["net"], v["own"] - v["reference"])
                self.assertEqual(v["shift"], v["net"] - x["standard"]["net"])

    def test_unpaired_or_tainted_data_cannot_enter_page(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            s = json.loads((review.PUBLIC / "summary.json").read_bytes())
            for name in ("comparisons.csv", "conditions.csv"):
                (path / name).write_bytes((review.PUBLIC / name).read_bytes())
            file = path / "conditions.csv"
            file.write_bytes(file.read_bytes().splitlines(keepends=True)[0])
            (path / "summary.json").write_text(json.dumps(s))
            with self.assertRaises(ValueError):
                table_preview.dataset(path)
            s["files"][file.name] = sha(file.read_bytes())
            (path / "summary.json").write_text(json.dumps(s))
            with self.assertRaises(ValueError):
                table_preview.dataset(path)

    def test_deep_contacts_remain_distinct(self):
        xs = read("depth.csv")
        self.assertTrue(all(int(x["shortest"]) > 120 for x in xs))
        subset = [x for x in xs if x["down"] == "1" and x["grid"] == "square"]
        self.assertEqual(len(subset), 38)
        self.assertEqual(len({x["seed"] for x in subset}), 15)
        self.assertFalse(any(x["beforeLookout"] == "1" for x in subset))
        self.assertEqual(
            [x["seed"] for x in subset if x["couldReach"] == "1"], ["366412002"]
        )
