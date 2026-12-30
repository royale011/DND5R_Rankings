import json
import unittest
from copy import deepcopy

from strength.adventure import event_report as report
from strength.adventure import event_trials as study


class MatchedChecks(unittest.TestCase):
    def test_original_and_named_events(self):
        result = report.verify()
        self.assertEqual(result["cases"], 5120)
        self.assertEqual(result["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(result["rankEligible"])

    def test_second_search_uses_a_new_trial(self):
        a = report.audit
        left = [a.face("4E.17", n, ["Investigation"], 1, 0, 20) for n in study.SEEDS]
        right = [a.face("4E.17", n, ["Investigation"], 2, 0, 20) for n in study.SEEDS]
        self.assertNotEqual(left, right)
        self.assertEqual(sum(x >= 6 for x in left), 46)

    def test_no_free_second_opening(self):
        with (report.PUBLIC / "rows.jsonl").open("rb") as s:
            for q, b in zip(study.scheduled(), s, strict=False):
                if q["day"] == "3D" and q["arm"] == "paired" and q["action"] == "retry":
                    row = json.loads(b)
                    break
            else:
                self.fail("missing retry")
        altered = deepcopy(row)
        altered["value"]["attempts"][0][1] = "completion"
        with self.assertRaisesRegex(ValueError, "re-entry"):
            report.audit.inspect(q, altered)
        altered = deepcopy(row)
        altered["rolls"][-1][1][0][1] += 1
        with self.assertRaisesRegex(ValueError, "random word"):
            report.audit.inspect(q, altered)
        altered = deepcopy(row["value"])
        altered["moves"][0][-1] = 0
        with self.assertRaises(report.grid.RangeConflict):
            report.audit.geometry(q["mode"], (), altered)
