"""Payment, the spirit's decision, timing, geometry, actual health and actual receipt."""

import unittest
from copy import deepcopy

from strength.adventure import draw_report as records
from strength.adventure import rescue_recall_report as report
from strength.adventure import rescue_watch_report as later


class Recovery(unittest.TestCase):
    def test_every_return(self):
        for scene in ("guard", "sentence"):
            result = report.verify(scene)
            self.assertEqual(result["runs"], 4608)
            self.assertFalse(result["rankEligible"])
            self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})

    def test_refusal_contact_and_cost(self):
        rows = records.restore(report.folder("sentence"), "4A")[2]
        good = next(
            p
            for p in rows
            if any(
                e["kind"] == "return-attempt" and e["accepted"] and e["id"] == "Wizard"
                for e in p["observation"]["events"]
            )
        )
        for key, bad in (
            ("feet", 10),
            ("penalty", 0),
            ("hp", 1),
            ("after", [1, False]),
            ("accepted", False),
        ):
            r = deepcopy(good["observation"])
            e = next(
                e
                for e in r["events"]
                if e["kind"] == "return-attempt"
                and e["accepted"]
                and e["id"] == "Wizard"
            )
            e[key] = bad
            with self.assertRaises(ValueError):
                report.check_life(good["input"], r)
        priest = next(
            p
            for p in rows
            if any(
                e["kind"] == "return-attempt" and e["id"] == "Cleric" and e["stopped"]
                for e in p["observation"]["events"]
            )
        )
        fake = deepcopy(priest["observation"])
        next(
            e
            for e in fake["events"]
            if e["kind"] == "return-attempt" and e["id"] == "Cleric"
        )["after"][1] = True
        self.assertRaises(ValueError, report.check_life, priest["input"], fake)

    def test_clearance_is_a_precondition_not_free_delivery(self):
        summary = later.verify()
        self.assertEqual(summary["runs"], 352)
        self.assertEqual(summary["grid"]["primary"], "square")
        sample = records.restore(later.PUBLIC, "4A")[2]
        family = {
            x["input"]["watch"]: x
            for x in sample
            if x["input"]["study"] == "legacy"
            and x["input"]["mode"] == "square"
            and not x["input"]["control"]
            and x["input"]["crossing"]
        }
        baseline = family["accept"]["observation"]
        self.assertFalse(baseline["views"][-1]["delivered"])
        self.assertEqual(baseline["later"]["recipient"], "Rogue")
        self.assertEqual(
            family["refuse"]["observation"]["later"]["outcome"], "declined"
        )
        self.assertEqual(
            family["delegate"]["observation"]["later"]["recipient"], "Warlock"
        )
        for key in ["age", "clock", "holder", "feature"]:
            fake = deepcopy(baseline)
            v = fake["later"]
            if key == "age":
                next(e for e in v["journal"] if e["kind"] == "stable")["due"] -= 1
            if key == "clock":
                v["checks"][-1][0] -= 1
            if key == "holder":
                v["custody"][0] = "Valithria"
            if key == "feature":
                v["team"][1][4] = True
            with self.assertRaises(ValueError):
                later.follow(family["accept"]["input"], fake)

    def test_blocker_is_not_a_player_failure(self):
        sample = records.restore(later.PUBLIC, "4A")[2]
        family = {
            x["input"]["crossing"]: x
            for x in sample
            if x["input"]["seed"] == 76001848
            and x["input"]["mode"] == "square"
            and x["input"]["control"]
            and x["input"]["watch"] == "wait"
        }
        hard, soft = (family[b]["observation"]["later"] for b in (False, True))
        self.assertEqual(hard["outcome"], "blocked")
        self.assertEqual(soft["outcome"], "received")
        self.assertEqual(hard["words"], soft["words"])
        x = deepcopy(family[True])
        x["input"]["crossing"] = False
        x["observation"]["later"]["crossing"] = False
        self.assertRaises(ValueError, later.follow, x["input"], x["observation"])
