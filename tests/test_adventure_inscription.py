"""A named depiction, a real report, an absent witness and an unavailable channel."""

import csv
import unittest
from copy import deepcopy

from strength.adventure import inscription as plan
from strength.adventure import inscription_report as report


class Recognition(unittest.TestCase):
    def test_sources_and_replay(self):
        self.assertEqual(set(plan.source()), {"51b", "b3c", "b72"})
        data = report.verify()
        self.assertFalse(data["rankEligible"])
        self.assertEqual(data["cases"], len(plan.ORDERS) * 512)

    def test_blocked_and_late_are_different_from_delivered(self):
        with (report.PUBLIC / "cases.csv").open(encoding="utf-8-sig") as f:
            cards = list(csv.DictReader(f))
        for r in cards:
            if r["layout"] == "near" or r["source"] in (
                "inaudible",
                "listen-silent",
                "listen-muted",
                "silent",
                "name",
                "late-report",
                "name-relay",
                "listen-name",
            ):
                self.assertEqual(r["received"], "0")
            if r["source"] in (
                "name",
                "name-relay",
                "listen-name",
                "silent",
                "inaudible",
            ):
                self.assertEqual((r["identified"], r["cooperated"]), ("0", "0"))

    def test_forging_a_message_is_not_knowledge(self):
        x = next(
            e
            for e in report.past.restore(report.PUBLIC)
            if e["input"]["layout"] == "apart"
        )
        q = x["input"]
        for route in ("relay", "listen"):
            r = deepcopy(
                x["result"][list(plan.ORDERS).index(route)]["main"]["observation"]
            )
            self.assertEqual(report.assess(q, route, r), (True, 1))
            self.assertRaises(
                ValueError, report.assess, {**q, "layout": "near"}, route, r
            )
            r["messages"][0]["received"]["facts"][0]["provenance"]["from"] = "warlock"
            self.assertRaises(ValueError, report.assess, q, route, r)
