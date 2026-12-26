"""Additional seeds stay separate from the openings used to develop the rule."""

import unittest
from copy import deepcopy

from strength.adventure import draw_report as records
from strength.adventure import rescue_focus_report as focus
from strength.adventure import rescue_repeat_report as report
from strength.adventure import rescue_trials as trials


class Verification(unittest.TestCase):
    def test_disjoint_panels(self):
        first = {q["seed"] for q in trials.schedule("guard")}
        second = {q["seed"] for q in report.study.inputs("guard")}
        third = {q["seed"] for q in focus.plan.inputs()}
        self.assertEqual((len(first), len(second), len(third)), (128, 128, 64))
        self.assertEqual(len(first | second | third), 320)

    def test_every_fresh_route(self):
        for name, n in (("guard", 2048), ("reserve", 2048), ("peril", 3072)):
            result = report.verify(name)
            self.assertEqual(result["runs"], n)
            self.assertFalse(result["rankEligible"])
            self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})

    def test_targeting_and_armor(self):
        result = focus.verify()
        self.assertEqual(result["runs"], 3072)
        self.assertFalse(result["rankEligible"])
        self.assertEqual(result["grid"]["primary"], "square")
        sample = records.restore(focus.PUBLIC, "4A")[2]
        x = next(
            x
            for x in sample
            if x["input"]["request"]["armor"]
            and any(
                e["kind"] == "nearest" and e["chosen"] == "Wizard"
                for e in x["observation"]["events"]
            )
        )
        r = deepcopy(x["observation"])
        r["request"] = x["input"]
        r["armor"]["remaining"] = 4
        self.assertRaises(ValueError, focus.inspect, x["input"]["mode"], 0, r)
        r["armor"]["remaining"] = 3
        next(
            e for e in r["events"] if e["kind"] == "nearest" and e["chosen"] == "Wizard"
        )["chosen"] = "Rogue"
        self.assertRaises(ValueError, focus.inspect, x["input"]["mode"], 0, r)
