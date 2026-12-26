import copy
import json
import subprocess
import tempfile
import unittest
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import stone_days as days
from strength.adventure import stone_report as report
from strength.adventure import stone_routes as routes
from strength.adventure.field_challenges import Check


def records():
    return {
        (r["seed"], r["plan"]): r
        for r in map(json.loads, (days.PUBLIC / "full.jsonl").read_bytes().splitlines())
    }


class Stone(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = records()
        _, cls.pending = days.inputs()
        cls.front = {
            r["seed"]: r
            for r in map(
                json.loads, (days.PUBLIC / "prefix.jsonl").read_bytes().splitlines()
            )
        }

    def test_not_a_replacement_day(self):
        report_data = report.verify()
        self.assertFalse(report_data["rankEligible"])
        self.assertEqual(
            (len(self.front), len(self.pending), len(self.rows)), (512, 22, 528)
        )
        data = report_data["conditions"]
        self.assertEqual(data["immediate"]["zeroHP"], 9)
        self.assertEqual(data["short"]["zeroHP"], 1)
        self.assertEqual(data["short"]["castRanks"], {"2": 17, "1": 2})
        self.assertEqual(data["low"]["castRanks"], {"1": 19})
        self.assertEqual(
            data["ropeNight"]["halvesByTime"],
            {"57600": [0, 0], "171000": [44, 44], "430200": [44, 44]},
        )
        self.assertEqual(data["ropeInside"]["halvesByTime"]["430200"], [22, 44])
        self.assertEqual(data["waitFive"]["halvesByTime"]["430200"], [0, 0])
        self.assertEqual(data["waitFive"]["withdrew"], 22)
        self.assertEqual(data["town"]["halvesByTime"]["430200"], [0, 0])

    def test_face_enumeration_and_tail(self):
        # Brute force the threshold and strength save separately.
        for dc, bonus in product((5, 15), (0, 4)):
            faces = list(
                product(
                    range(1, 21), range(1, 21), range(1, bonus + 1) if bonus else [0]
                )
            )
            passed = sum(a - 1 + b >= dc for a, _, b in faces)
            fall = sum(a - 1 + b <= dc - 5 and s - 1 < 10 for a, s, b in faces)
            total = len(faces)
            x = routes.hazards(Check(-1), -1, dc, bonus)
            self.assertEqual(
                x, (F(passed, total), F(total - passed - fall, total), F(fall, total))
            )
            p, s, f = x
            self.assertEqual(routes.repeat(x, 2), (p + s * p, s * s, f + s * f))
            self.assertEqual(sum(routes.repeat(x)), 1)
        self.assertEqual(routes.hazards(Check(-1), -1, 5, 4)[2], 0)
        self.assertEqual(
            routes.exact()["hearing"]["40"], {"quiet": "5/12", "normal": "11/12"}
        )
        with self.assertRaises(ValueError):
            routes.repeat((0, 1, 0))

    def test_catch_fabricated_payments_guards_and_shortcuts(self):
        def reject(plan, change):
            r = copy.deepcopy(self.rows[2255049, plan])
            change(r)
            with self.assertRaises(ValueError):
                report.check_row(r, self.pending[r["seed"]], self.front[r["seed"]])

        reject("low", lambda r: r["rests"][0]["after"][0]["slots"].__setitem__(1, 2))
        reject("short", lambda r: r["final"][1].update(ready=True))
        reject("exposed", lambda r: r["rests"][-1]["after"][0].update(hp=1))
        reject("rope", lambda r: r["cache"].update(secured=None))
        reject("rope", lambda r: r["passages"].pop())
        reject("rope", lambda r: r["checks"][0].update(result="stalled"))
        reject("rope", lambda r: r["guards"]["moves"].append(r["guards"]["moves"][0]))
        reject("waitFive", lambda r: r["guards"]["passed"].pop())
        reject("immediate", lambda r: r["fall"].update(coals=0))
        reject("immediate", lambda r: r.update(withdrawal=True))
        reject("immediate", lambda r: r["checks"][1].update(at=r["checks"][0]["at"]))

    def test_ability_timing_still_matters(self):
        for team in ("mixed", "bard"):
            result = report.verify()["roles"][team]
            self.assertEqual(result["changes"]["1,0"], 89)
            self.assertEqual(result["matchedCleanPassages"]["fewer"], 88)
            self.assertEqual(result["matchedCleanPassages"]["maxSaved"], "3/17")
            self.assertEqual(
                result["cells"]["fixed_repeat"]["signs"], {"cost": 358, "equal": 217}
            )
            self.assertTrue(
                all(r["changedHelperSign"] == 0 for r in result["cells"].values())
            )

    def test_rebuild_original_actors_and_transfers(self):
        with tempfile.TemporaryDirectory() as path:
            child = days.edition.build(Path(path))
            self.assertEqual(child.name, report.verify()["edition"])
            req = [
                {"seed": seed, "plan": p}
                for seed, p in [
                    (2255049, "immediate"),
                    (2255049, "low"),
                    (2255268, "rope"),
                    (2255051, "replace"),
                    (2467320, "oldNavigation"),
                    (2467228, "waitFive"),
                    (2467228, "exposed"),
                ]
            ]
            rows = subprocess.check_output(
                [*days.NODE, days.PLAY, child, json.dumps(req)]
            ).splitlines()
            self.assertEqual(
                [json.loads(v) for v in rows],
                [self.rows[r["seed"], r["plan"]] for r in req],
            )
            original = Path(path) / "previous" / "actual" / days.edition.FRONT
            values = subprocess.check_output(
                [*days.NODE, days.PREFIX, child, original, "[2255021,2467228]"]
            )
            self.assertEqual(
                list(map(json.loads, values.splitlines())),
                [self.front[i] for i in (2255021, 2467228)],
            )
