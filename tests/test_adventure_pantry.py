import gzip
import json
import unittest
from copy import deepcopy

from strength import steading_choices as display
from strength.adventure import pantry_report as run
from strength.adventure.captive_report import data


class Pantry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = run.original()
        cls.traces = json.loads(gzip.decompress((run.OUT / run.TAPE).read_bytes()))
        cls.rows = data(run.OUT / "routes.csv")

    def test_complete(self):
        self.assertEqual(run.verify(), 54)
        self.assertEqual(display.PAGE.read_bytes(), display.render())
        for key in self.old:
            for arm in ("east", "west", "roll"):
                t = self.traces[arm + "-" + str(key[0]) + "-" + key[1]]
                self.assertEqual(t["mark"], self.old[key]["mark"])
                self.assertFalse(t["rankEligible"])
        for row in self.rows:
            self.assertLessEqual(int(row["earned"]), int(row["ceiling"]))
            if row["arm"] in ("watch", "open"):
                self.assertEqual(row["stop"], "implementation-gap")
                self.assertEqual(int(row["ceiling"]) - int(row["earned"]), 10)
            if row["arm"] == "pass":
                self.assertEqual(row["stop"], "empty-handed-at-camp")

    def test_only_the_hidden_door_floor(self):
        for k, v in self.old.items():
            d = "-" + str(k[0]) + "-" + k[1]
            _, a = run.analyze(self.traces["west" + d], "west", v)
            report, b = run.analyze(self.traces["roll" + d], "roll", v)
            self.assertEqual(len(a), 3)
            self.assertEqual([e[:3] for e in a[: len(b)]], [e[:3] for e in b])
            self.assertTrue(all(e[3] for e in a))
            self.assertEqual(bool(report["failed"]), any(e[2] < 10 for e in a))
            self.assertEqual(report["delivered"], int(not report["failed"]))

    def test_reject_shortcuts(self):
        for failure in (
            "floor",
            "cost",
            "secret",
            "carrier",
            "report",
            "coin",
            "missing",
        ):
            with self.subTest(failure):
                t = deepcopy(self.traces["west-27122301-default"])
                survey = t["examination"]
                trail = survey["trail"]
                if failure == "floor":
                    next(e for e in trail if e["action"] == "check stonework")[
                        "floor"
                    ] = 1
                if failure == "cost":
                    survey["travel"][0][5] = 0
                if failure == "secret":
                    trail.remove(
                        next(
                            e for e in trail if e.get("door") == "d32-a" and e["passed"]
                        )
                    )
                if failure == "carrier":
                    t["report"]["receipt"]["from"] = "rogue"
                if failure == "report":
                    next(e for e in survey["track"] if e["action"] == "describe route")[
                        "to"
                    ] = "wizard"
                if failure == "coin":
                    next(e for e in trail if e["action"] == "false vault")[
                        "approachChests"
                    ] = True
                if failure == "missing":
                    t["mark"]["at"] += 6
                with self.assertRaises(ValueError):
                    run.analyze(t, "west", self.old[27122301, "default"])

    def test_keeps_independent_objectives(self):
        self.assertTrue(
            all(
                int(x["earned"]) == 45 * int(x["halted"]) + 10 * int(x["delivered"])
                for x in self.rows
            )
        )
        for side in ("split", "default"):
            sel = [q for q in self.rows if q["route"] == side]
            self.assertEqual(
                sum(q["arm"] == "west" and q["delivered"] == "1" for q in sel), 8
            )
            self.assertTrue(any(q["arm"] == "roll" and q["failed"] for q in sel))
