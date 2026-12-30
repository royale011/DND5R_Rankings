"""Check the decision before a commitment and the post-payment witness separately."""

import csv
import unittest
from collections import Counter
from copy import deepcopy

from strength.adventure import exit_audit as audit
from strength.adventure import exit_evidence as archive
from strength.adventure import exit_report as report
from strength.adventure import exit_trials as trials


def read(name):
    with (archive.PUBLIC / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class RouteCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = {}
        for item in archive.restore():
            q = item["input"]
            if (
                q["seed"] in (22146125, 24430127, 25977207)
                and not q["control"]
                and q["plan"] == "care"
                and (q["layout"] == "apart") == (q["seed"] == 22146125)
            ):
                cls.records[q["seed"]] = item
            if len(cls.records) == 3:
                break

    def sample(self, seed):
        x = deepcopy(self.records[seed])
        return x["input"], x["result"]

    def test_rebuild_not_rank(self):
        header = report.verify()
        self.assertEqual(
            (
                header["oldControls"],
                header["openings"],
                header["replays"],
                header["rosterPairs"],
            ),
            (512, 1568, 12544, 6272),
        )
        self.assertFalse(header["rankEligible"])

    def test_switch_only_after_committed_spell(self):
        q, b = self.sample(22146125)
        report.compare(q, b)
        fourth, _ = audit.evidence(b)
        self.assertEqual(fourth["id"], "wizard")
        self.assertEqual(
            (fourth["post"]["move"], fourth["post"]["dash"]), (True, False)
        )
        self.assertEqual(audit.flags(b["hold"]), (True, False))
        self.assertEqual(audit.flags(b["signal"]), (True, True))
        hold, go = (b[k]["observation"] for k in ("hold", "signal"))
        self.assertEqual(hold["end"][0][3], True)
        self.assertEqual(go["end"][0][2], 3)
        self.assertEqual(
            [
                x["spent"]
                for x in go["events"]
                if x["type"] == "aid-route" and x["id"] == "wizard"
            ],
            [20, 10, 10],
        )
        fourth["post"]["checksum"] = "b" * 64
        with self.assertRaises(ValueError):
            audit.evidence(b)

    def test_different_expenditure_and_injury_stay_in_the_chosen_branch(self):
        q, b = self.sample(25977207)
        report.compare(q, b)

        def spells(name):
            return [
                e[4]
                for e in b[name]["observation"]["paid"]
                if e[1] == "cleric" and e[2] >= 18
            ]

        self.assertEqual(spells("hold"), ["Healing Word"])
        self.assertEqual(spells("signal"), [])
        self.assertTrue(audit.tradeoffs(b)["alsoSlotsDiffer"])
        b["signal"]["observation"]["end"] = b["hold"]["observation"]["end"]
        with self.assertRaises(ValueError):
            report.compare(q, b)

    def test_no_credit_from_another_action_or_after_the_clock(self):
        q, b = self.sample(24430127)
        report.compare(q, b)
        self.assertEqual(audit.flags(b["hold"]), (False, True))
        self.assertEqual(audit.flags(b["insist"]), (True, False))
        test = audit.tradeoffs(b)
        self.assertTrue(test["trade"] and test["separateOnly"])
        self.assertFalse(test["anyTogether"])
        r = b["insist"]["observation"]
        self.assertEqual(r["objective"]["rooms"][0], "passage-13")
        self.assertEqual(r["loc"]["wizard"], "retreat-safe")
        self.assertEqual(
            [
                e["at"]
                for e in r["events"]
                if e["type"] == "aid-route" and e["id"] == "wizard"
            ],
            [24, 24, 30],
        )
        r["withdrawal"]["arrivals"].append(
            {"id": "wizard", "at": 30, "from": "passage-13", "actionId": "u"}
        )
        with self.assertRaises(ValueError):
            report.compare(q, b)

    def test_rejects_replaced_state_missing_controls_and_extra_main(self):
        for reason in ("before", "activated", "missing", "altered"):
            q, b = self.sample(24430127)
            point = next(
                t for t in b["insist"]["points"] if t["t"] == 4 and t["id"] == "wizard"
            )
            if reason == "before":
                point["pre"] = "a" * 64
            elif reason == "activated":
                point["post"]["dash"] = True
            elif reason == "missing":
                del b["hold"]
            else:
                b["insist"]["statuses"][-1]["checksum"] = "e" * 64
            with self.assertRaises(ValueError):
                report.compare(q, b)

    def test_group_denominators_and_closed_door(self):
        rows = read("witnesses.csv")
        self.assertEqual(
            Counter(x["cohort"] for x in rows),
            {"original": 512, "fresh": 512, "validation": 512, "blocked": 32},
        )
        self.assertTrue(
            all(
                x[k] in ("S", "-")
                for x in rows
                if x["cohort"] == "blocked"
                for k in trials.NAMES
            )
        )
        ordinary = [x for x in rows if x["cohort"] != "blocked"]
        self.assertEqual(len({x["seed"] for x in ordinary}), 192)
        self.assertEqual(sum(int(x["missedExit"]) for x in ordinary), 81)
        self.assertEqual(sum(int(x["trade"]) for x in ordinary), 5)
        self.assertEqual(sum(int(x["separateOnly"]) for x in ordinary), 166)
        fresh = [x for x in ordinary if x["cohort"] == "validation"]
        self.assertEqual(
            [
                sum(x[k] == "B" for x in fresh)
                for k in ("base", "conserve", "signal", "joint")
            ],
            [253, 299, 285, 331],
        )
        self.assertEqual(sum(x["joint"] != "B" and x["base"] == "B" for x in fresh), 19)
        self.assertEqual(sum(x["joint"] == "B" and x["base"] != "B" for x in fresh), 97)
