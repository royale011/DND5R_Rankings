import csv
import unittest
from collections import Counter
from unittest.mock import patch

from strength import table_preview
from strength.adventure import (
    courier_limit,
    courier_report,
    courier_sight,
    harbour_report,
)
from strength.adventure import harbour_audit as a
from strength.adventure import harbour_bundle as bundle
from strength.adventure import signal_ledger as ledger


def rows(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class FloorPlan(unittest.TestCase):
    def test_both_buildings(self):
        a.geography()
        for j in (88, 93):
            self.assertFalse(a.visual(110, j, True))
            self.assertFalse(a.visual(109, j, True))
            self.assertFalse(a.visual(108, j, False))
            self.assertTrue(a.visual(108, j, True))
            self.assertTrue(a.visual(106, j, False))
            self.assertEqual(
                a.corners(tuple(a.board.TRACK[108]), tuple(a.board.TRACK[j])), 1
            )
        self.assertTrue(all(a.visual(k, 84, True) for k in range(97, 108)))

    def test_price_only_inherits_local_carry(self):
        self.assertEqual(a.path("square", 110, 106)[0], 20)
        self.assertEqual(a.path("alternating", 110, 99)[0], 65)
        self.assertEqual(a.path("alternating", 108, 99)[0], 55)
        self.assertEqual(
            a.board.span("alternating", a.board.TRACK[99], a.board.TRACK[88]), 60
        )

    def test_footprint_and_breath(self):
        src, dst = (170, 80, 5), (170, 75, 5)
        self.assertTrue(courier_limit.possible(1, src, dst))
        self.assertFalse(courier_limit.possible(3, src, dst))
        chosen = courier_sight.view((160, 90, 10), (175, 60, 5))
        self.assertTrue(chosen["through"] and chosen["center"])
        self.assertEqual(chosen["lines"], 4)
        self.assertEqual(chosen["from"], [167.5, 82.5, 10])
        self.assertEqual(chosen["bonus"], 0)

    def test_wrong_dataset(self):
        data = ledger.read(harbour_report.PUBLIC, "corner")
        key = next(k for k in data if k.startswith("corner-"))
        data[key] += b" "
        with self.assertRaises(ValueError):
            next(bundle.restore(data, "corner"))
        with (
            patch.object(table_preview, "sha", return_value="wrong"),
            self.assertRaises(ValueError),
        ):
            table_preview.latest({}, harbour_report.PUBLIC, courier_report.PUBLIC)

    def test_no_missing_or_combined_transport(self):
        data = table_preview.dataset()
        self.assertEqual(len(data["courier"]), 16)
        for k, v in data["courier"].items():
            self.assertIn("/mixed/", k)
            self.assertNotIn("net", data["scout"][k])
            self.assertEqual(set(v), {"search", "match"})
            self.assertEqual(v["match"]["arrived"], v["search"]["arrived"])
            for case in v.values():
                self.assertLessEqual(case["installed"] + case["dropped"], case["took"])


class Rebuild(unittest.TestCase):
    def test_entire_harbour(self):
        meta = harbour_report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(sum(meta["runs"].values()), 1624)
        contacts = rows(harbour_report.PUBLIC, "contacts")
        self.assertEqual(len(contacts), 1624)
        first = [
            v
            for v in contacts
            if v["arm"] == "ordinary" and v["policy"] == "corner" and v["look"] == "1"
        ]
        self.assertEqual(Counter(x["firstFrom"] for x in first), {"108": 7})
        self.assertTrue(
            all(
                x["fresh"] == "1"
                and (not x["incoming"] or int(x["incoming"]) >= int(x["when"]))
                for x in first
            )
        )
        self.assertEqual(sum(int(x["confirmed"]) for x in first), 4)
        self.assertEqual(sum(int(x["underFire"]) for x in first), 3)
        self.assertEqual(
            {
                v["rescuer"]: v["status"]
                for v in first
                if v["seed"] == "356412023" and v["grid"] == "square"
            },
            {"Bard": "stable-left", "Guard": "dead-after"},
        )

    def test_entire_mixed_roster_slice(self):
        meta = courier_report.verify()
        self.assertFalse(meta["rankEligible"])
        self.assertEqual(meta["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(
            meta["clearance"], {"control": 32, "affected": 145, "shared": 1123}
        )
        self.assertEqual(sum(meta["counts"].values()), 2574)
        cases = rows(courier_report.PUBLIC, "delivery")
        self.assertEqual(len(cases), 4096)
        for x in cases:
            if x["installed"] == "1":
                self.assertEqual(x["owner"], x["actor"])
                self.assertEqual(x["site"], "cove")
                self.assertLess(int(x["leave"]), 61200)
                self.assertEqual(int(x["return"]) - int(x["leave"]), 8400)
                self.assertGreaterEqual(int(x["install"]), int(x["return"]))
        summary = rows(courier_report.PUBLIC, "groups")
        self.assertTrue(all(v["n"] == "64" for v in summary))
        n = Counter()
        for x in summary:
            if x["seat"] != "Ref":
                n[x["grid"], x["order"]] += int(x["installed"])
        self.assertEqual(
            n,
            {
                ("square", "search"): 51,
                ("square", "match"): 111,
                ("alternating", "search"): 35,
                ("alternating", "match"): 130,
            },
        )
        self.assertEqual(len(rows(courier_report.PUBLIC, "paired")), 2048)
