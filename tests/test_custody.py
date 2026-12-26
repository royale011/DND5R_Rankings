"""Keep action windows separate from outcomes and repetitions from road starts."""

import unittest
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path
from tempfile import TemporaryDirectory

from strength import custody_view as view
from strength.adventure import custody_after as extra
from strength.adventure import custody_report as r
from strength.adventure import custody_summary as stats
from strength.adventure import custody_verify as audit
from strength.adventure import grid_policy as grid
from strength.adventure.chapter_trials import save


def rows(name):
    return r.read_table(
        r.PUBLIC / (name + ".csv" + (".gz" if name in r.COMPRESSED else ""))
    )


def check_order():
    gate = {
        "by": "guard",
        "round": 1,
        "seq": 2,
        "at": 1,
        "start": [2, 2],
        "immediate": False,
    }
    cmd = gate | {"wolf": "wolf", "faces": [], "ok": True, "cost": 1}
    w = {
        "by": "other",
        "round": 1,
        "seq": 1,
        "at": 1,
        "body": [{"hp": 0}],
        "guards": [gate | {"seen": ["wolf"]}],
        "orders": [cmd],
        "threats": [{"id": "wolf"}],
        "spent": ["wolf"],
        "called": ["wolf"],
        "turns": [{"by": "wolf", "round": 1, "seq": 3, "at": 1, "called": True}],
    }
    op = {
        "pack": {"turns": [[1, 0, "other", 1], [1, 1, "wolf", 1]]},
        "relief": {"clock": [[1, 1, "guard", 1]]},
        "interruptions": [w],
        "stop": "down",
    }
    return {"contact": {"operation": op}, "q": {"seed": 42, "custody": "willing"}}, w


class Custody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = r.public()
        cls.runs = rows("routes")
        cls.regular = [x for x in cls.runs if x["mode"] == "quiet"]

    def test_traffic(self):
        self.assertFalse(self.proof["rankEligible"] or self.proof["scoresWritten"])
        self.assertEqual(self.proof["primary"], "square")
        self.assertTrue(
            all(not v["quarantined"] for v in self.proof["geometry"].values())
        )
        self.assertEqual(len(self.regular), 3954)
        self.assertEqual(
            len({x["seed"] for x in self.regular if int(x["hitWindow"])}), 18
        )
        self.assertEqual(sum(int(x["hitWindow"]) for x in self.regular), 410)
        self.assertEqual(
            sum(int(x["crossing"]) for x in self.regular if not int(x["face"])), 64
        )

    def test_actual_turn(self):
        x, w = check_order()
        audit.clock(x)
        w["orders"][0]["seq"] = 1
        with self.assertRaisesRegex(ValueError, "borrowed turn"):
            audit.clock(x)
        x, w = check_order()
        w["guards"][0]["seen"] = []
        with self.assertRaisesRegex(ValueError, "unobserved"):
            audit.clock(x)
        x, w = check_order()
        w["guards"][0]["seen"].append("other wolf")
        w["orders"].append(w["orders"][0] | {"wolf": "other wolf"})
        with self.assertRaisesRegex(ValueError, "duplicate action"):
            audit.clock(x)

    def test_distinct_movement_costs(self):
        end, phase, cost = audit.steps(
            "alternating", {"point": [10, 12], "step": 5}, (9, 13), 0
        )
        self.assertEqual((end, phase, cost), ((10, 12), 1, 5))
        with self.assertRaises(grid.RangeConflict):
            audit.steps("alternating", {"point": [9, 13], "step": 5}, end, phase)
        self.assertEqual(
            audit.steps("alternating", {"point": [9, 13], "step": 10}, end, phase)[2],
            10,
        )
        for mode in grid.MODES:
            with self.assertRaises(grid.RangeConflict):
                audit.steps(mode, {"point": [11, 11], "step": 5}, (11, 10), 0, True)
            self.assertEqual(
                audit.steps(mode, {"point": [11, 11], "step": 10}, (11, 10), 0, True)[
                    2
                ],
                10,
            )
            self.assertEqual(
                audit.steps(mode, {"point": [11, 13], "step": 10}, (11, 12), 0, True)[
                    2
                ],
                10,
            )

    def test_every_wolf_has_its_own_deadline(self):
        for w in rows("windows"):
            if w["complied"] == "1":
                self.assertFalse(w["target"])
            if w["turn"]:
                self.assertGreater(int(w["turn"]), int(w["seq"]))
                for receipt in w["checks"].split():
                    self.assertLess(
                        int(receipt.split("@")[1].split("=")[0]), int(w["turn"])
                    )
            if w["hit"] == "True" and w["beforeDead"] == "False" and int(w["failures"]):
                self.assertEqual(w["afterDead"], "True")

    def test_urgency_is_not_training(self):
        groups = defaultdict(Counter)
        for t in rows("emergencies"):
            for k in (
                "possible",
                "acted",
                "halted",
                "all",
                "dead",
                "hostage",
                "village",
            ):
                groups[t["mode"]][k] += int(t[k])
        a = groups["approach"]
        self.assertEqual(
            [a[k] for k in ("possible", "acted", "halted", "all")], [331, 229, 68, 29]
        )
        self.assertEqual(groups["willing"]["all"], 106)
        self.assertEqual(groups["call"]["all"], 244)
        self.assertEqual(
            {(v["hostage"], v["village"]) for v in groups.values()}, {(2, 8)}
        )

    def test_equipment_in_its_own_experiment(self):
        data = rows("guards")
        self.assertEqual(len(data), 410 * 3)
        self.assertEqual(len({r0["parent"] for r0 in data}), 410)
        self.assertTrue(
            all(not int(a["taken"]) for a in data if a["ground"] == "guard")
        )
        self.assertTrue(any(int(a["blade"]) for a in data if a["ground"] == "take"))
        self.assertTrue(all(int(a["returned"]) <= int(a["taken"]) for a in data))
        self.assertEqual(
            {a["seed"] for a in data if a["oldLife"] != a["life"]}, {"119221007"}
        )

    def test_holdings_and_outcomes(self):
        for t in rows("summary"):
            self.assertEqual(t["n"], "64")
            for s in ("full_", "ref_"):
                self.assertEqual(
                    sum(F(t[s + k]) for k in ("village", "dead", "uncertain")), 256
                )
                self.assertEqual(
                    F(t[s + "confirmed"]),
                    (75 * F(t[s + "cargo"]) + 25 * F(t[s + "hostage"])) / 64,
                )
            self.assertEqual(
                F(t["gap"]), F(t["full_confirmed"]) - F(t["ref_confirmed"])
            )
        self.assertFalse(
            any(F(t["net"]) for t in rows("changes") if t["mode"] != "quiet")
        )

    def test_corner_and_messenger(self):
        self.assertEqual(
            sum(t["stop"] == "limit" for t in rows("banks") if t["test"] == "both"), 8
        )
        self.assertTrue(
            all(
                t["stop"] == "down" and t["found"] == "1"
                for t in rows("corner")
                if t["test"] == "follow"
            )
        )
        visits = [t for t in rows("visits") if t["checkpoint"] == "contact-open"]
        self.assertEqual(len(visits), 21)
        self.assertEqual(sum(t["previous"] == "contact-open" for t in visits), 12)
        self.assertEqual(sum(int(t["standing"]) > 0 for t in visits), 5)
        self.assertEqual(sum(int(t["relay"]) for t in visits), 6)
        self.assertTrue(all(int(t["spare"]) > 0 and int(t["paidMove"]) for t in visits))

    def test_continuations_are_conditional(self):
        for x in rows("replicates"):
            self.assertEqual(int(x["n"]), 128)
            self.assertEqual(int(x["up"]), 18 if x["start"] == "down" else 128)
        data = view.model()
        self.assertEqual(data["rear"], {"11": 43, "10": 21, "01": 23, "00": 41})
        self.assertEqual(view.PAGE.read_bytes(), view.render())

    def test_cohorts_are_not_extra_road_starts(self):
        cases = view.repeatability()
        self.assertEqual(len(cases), 32)
        self.assertEqual(sum(x["gap"] * y["gap"] < 0 for x, y in cases.values()), 9)
        a, b = cases["1/scout/square/split"]
        self.assertEqual((a["gap"], b["gap"]), (8.59375, -5.46875))
        self.assertEqual((a["road"], b["road"]), ([1, 5], [1, 1]))
        self.assertEqual((a["cargo"], b["cargo"]), ([30, 26], [28, 30]))
        self.assertEqual(a["hostage"], b["hostage"])

    def test_rebuild(self):
        results = stats.aggregate(self.runs)
        results["replicates"] = extra.table(rows("resample"))
        for tab, name in (("initial_totals", "initial"), ("emergencies", "routes")):
            results[tab] = stats.samples([k for k in rows(name) if int(k["hitWindow"])])
        with TemporaryDirectory() as tmp:
            for key, values in results.items():
                save(Path(tmp), key, values)
                name = key + ".csv"
                self.assertEqual(
                    (r.PUBLIC / name).read_bytes(),
                    (Path(tmp) / name).read_bytes(),
                    name,
                )
