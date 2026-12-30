"""An intercepted message, an observation, and an assisted return need distinct evidence."""

import csv
import json
import unittest
from copy import deepcopy

from strength.adventure import grid_policy as grid
from strength.adventure import signal_audit as audit
from strength.adventure import signal_ledger as ledger
from strength.adventure import signal_report as report
from strength.adventure import signal_tables as tables


def rows(name):
    with (report.PUBLIC / (name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class Signal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = rows("interventions")
        cls.samples = rows("parties")

    def test_restore_from_repository(self):
        header = report.verify()
        self.assertEqual(header["records"], 6473)
        self.assertEqual(header["grid"], {"primary": "square", "quarantined": {}})
        self.assertFalse(header["rankEligible"])
        self.assertEqual(
            (header["alerts"], header["gateAlerts"], header["corrections"]),
            (137, 7, 25),
        )
        self.assertEqual(len(self.data), 2092)
        self.assertEqual(sum(int(x["selected"]) for x in rows("cases")), 6448)

    def test_whole_batch_fallback(self):
        check = {
            "square": {1: ["inconsistent diagonal"], 2: []},
            "alternating": {1: [], 2: []},
        }
        self.assertEqual(report.choose(check)["primary"], "alternating")
        check["alternating"][2].append("wrong location")
        with self.assertRaises(grid.RangeConflict):
            report.choose(check)
        del check["square"][2]
        with self.assertRaises(ValueError):
            report.choose(check)

    def test_interception_does_not_reveal_body(self):
        for r in self.data:
            if r["arm"] not in ("decoded", "room-decoded"):
                self.assertEqual(r["understood"], "0")
            if r["arm"] == "missed":
                self.assertEqual(r["call"], "0")
            if r["arm"] == "no-sortie":
                self.assertEqual((r["joined"], r["helperSafe"]), ("0", "1"))
            if r["joined"] == "1":
                self.assertGreaterEqual(int(r["depart"]), int(r["due"]))
            if r["located"] == "1":
                self.assertGreaterEqual(int(r["seenAt"]), int(r["depart"]))
                self.assertTrue(audit.can_see(int(r["from"]), int(r["found"])))
            else:
                self.assertEqual(r["found"], "")
            if r["arm"] == "no-assent":
                self.assertEqual(r["extracted"], "0")
            if r["team"] == "mixed":
                self.assertEqual(
                    (r["slots"], r["jump"], r["installed"]), ("0", "0", "")
                )
        self.assertTrue(
            any(r["enemyHeard"] == "1" and r["understood"] == "0" for r in self.data)
        )

    def test_safe_requires_an_actual_return(self):
        a = {"site": "cove", "hp": 0, "dead": False, "stable": True}
        self.assertEqual(tables.home(a), 1)
        for change in [{"site": "B2"}, {"dead": True}, {"stable": False}]:
            self.assertEqual(tables.home({**a, **change}), 0)

    def test_all_starts_including_uneventful(self):
        self.assertEqual(len(self.samples), 24)
        for x in self.samples:
            self.assertEqual(x["openings"], "64")
            self.assertEqual(int(x["first"]) - int(x["refFirst"]), int(x["net"]))
            self.assertEqual(int(x["gain"]) - int(x["loss"]), int(x["net"]))
        check = [
            x
            for x in self.samples
            if x["grid"] == "square" and x["seat"] == "Druid" and x["plan"] == "aura"
        ]
        self.assertEqual(
            {x["study"]: int(x["net"]) for x in check}, {"roster": 5, "gate": 13}
        )

    def test_cannot_rewrite_listener_or_reuse_concentration(self):
        path = report.PUBLIC
        parent = json.loads((path / "crew.json").read_bytes())
        m, j, r = next(ledger.unpack("restore", ledger.read(path, "restore"), parent))
        audit.relay(m, j, r)
        v = r["visit"]
        bill = v.get("first", v)["prior"]["next"]["renewal"]
        bill["charges"][0][5] = bill["charges"][0][4]
        with self.assertRaises(ValueError):
            audit.relay(m, j, r)
        m, j, r = next(ledger.unpack("rescue", ledger.read(path, "rescue"), parent))
        audit.settlement(m, j, r)
        bad = deepcopy(r)
        bad["rescue"]["mail"]["cue"]["readings"][0]["found"] = 93
        with self.assertRaises(ValueError):
            audit.heard(m, j, bad)

    def test_actual_increment_and_search_depth(self):
        def select(arm):
            return [
                x
                for x in self.data
                if x["grid"] == "square"
                and x["team"] == "fixed"
                and x["condition"] == "usual"
                and x["arm"] == arm
            ]

        for arm, scouts, helpers in (
            ("no-sortie", 4, 11),
            ("code", 5, 8),
            ("lip", 5, 11),
            ("cloak", 6, 11),
        ):
            panel = select(arm)
            self.assertEqual(len(panel), 11)
            self.assertEqual(len({x["seed"] for x in panel}), 5)
            self.assertEqual(sum(int(x["scoutSafe"]) for x in panel), scouts)
            self.assertEqual(sum(int(x["helperSafe"]) for x in panel), helpers)
            self.assertTrue(all(x["installedVsStay"] == "0" for x in panel))
        self.assertTrue(
            all(
                x["natural20"] == "1"
                for x in select("no-sortie")
                if x["installed"] == "1"
            )
        )
        self.assertTrue(
            any(
                x["installedVsStay"] == "1"
                and x["condition"] == "holdout"
                and x["arm"] == "code"
                and x["seed"] == "346412054"
                for x in self.data
            )
        )
        for x in self.data:
            if x["arm"] in ("lip", "covered-lip", "corner") and x["located"] == "1":
                self.assertGreaterEqual(int(x["from"]), int(x["boundary"]))

    def test_no_revival_from_an_unfinished_receipt(self):
        blob = ledger.block([b"42"])
        self.assertEqual(ledger.values(blob), [42])
        doc = json.loads(blob)
        for k, v in (("bytes", ledger.LIMIT + 1), ("values", 2), ("sha256", "0" * 64)):
            with self.assertRaises(ValueError):
                ledger.values(json.dumps({**doc, k: v}))
