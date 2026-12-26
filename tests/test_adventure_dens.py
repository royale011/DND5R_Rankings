"""The seven series reuse openings. No row qualifies as a score."""

import csv
import json
import unittest
from copy import deepcopy

from strength.adventure import dens_report as report
from strength.adventure import grid_policy

ROOT = report.PUBLIC
board = report.board


def read(label):
    with (ROOT / (label + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def pool(label):
    return list(map(json.loads, (ROOT / (label + ".jsonl")).read_bytes().splitlines()))


class ReturningFromB12(unittest.TestCase):
    def test_recover_every_run(self):
        checked = report.verify()
        self.assertFalse(checked["rankEligible"])
        self.assertEqual(checked["grid"], {"primary": "square", "quarantined": {}})
        self.assertEqual(checked["retreatPairs"], 312)
        self.assertEqual(
            checked["cases"],
            {
                "trail": 864,
                "repair": 979,
                "news": 768,
                "mirror": 320,
                "entry": 1024,
                "return": 312,
                "split": 768,
            },
        )
        self.assertEqual(sum(checked["cases"].values()), 5035)

    def test_corner_is_common_to_both_modes(self):
        for m in grid_policy.MODES:
            with self.assertRaises(grid_policy.RangeConflict):
                board.travel(m, [[165, 85, 5], [160, 90, 5]])
            self.assertEqual(len(board.course(m)), 47 if m == "square" else 50)
        self.assertFalse(report.survey.central(17))
        self.assertTrue(report.survey.central(16))

    def test_only_a_consistent_alternate_can_replace_square(self):
        batches = {k: {1: True} for k in grid_policy.MODES}

        def check(m, *_):
            grid_policy.consistent(m != "square", "bad step")

        self.assertEqual(grid_policy.choose(batches, check)["primary"], "alternating")
        with self.assertRaises(grid_policy.RangeConflict):
            grid_policy.choose(
                batches, lambda *_: grid_policy.consistent(False, "both")
            )
        with self.assertRaises(ValueError):
            grid_policy.choose({"square": {1: True}, "alternating": {2: True}}, check)

    def test_a_drop_is_not_death_or_delivery(self):
        rows = read("split")
        loose = [x for x in rows if x["stage"] == "loose"]
        self.assertEqual(
            [(x["seed"], x["openDrop"], x["installed"]) for x in loose],
            [("416412020", "1", "0")],
        )
        for x in rows:
            self.assertEqual(
                sum(int(x[k]) for k in ("safe", "dead", "inside")), 4 * int(x["second"])
            )

    def test_shared_hypothesis_never_combines_the_two_results(self):
        series = [
            x
            for x in read("paired")
            if x["grid"] == "square"
            and x["side"] == "east"
            and x["seat"] == "Barbarian"
        ]
        self.assertEqual(len(series), 19)
        old = {x["seed"] for x in series if x["usualInstalled"] == "1"}
        new = {x["seed"] for x in series if x["footInstalled"] == "1"}
        self.assertEqual(old, {"195733028", "208911026"})
        self.assertEqual(new, {"195733016", "208911020"})
        self.assertTrue(
            all(x["pilotInside"] == "1" for x in series if x["seed"] in new)
        )

    def test_two_waves_have_different_signs(self):
        rows = read("division")
        self.assertEqual(len(rows), 384)

        def gain(wave, plan):
            return sum(
                int(x["installedNet"])
                for x in rows
                if x["grid"] == "square"
                and x["wave"] == str(wave)
                and x["plan"] == plan
            )

        self.assertEqual(
            [
                gain(i, "confirmed") - gain(i, "stay")
                for i in report.ledger.split.STARTS
            ],
            [-1, 2],
        )

    def test_east_is_not_always_better_or_worse(self):
        rows = read("landing")
        for order, expected in [("first", (2, 7, 7)), ("reversed", (8, 0, 8))]:
            main = [
                x
                for x in rows
                if x["grid"] == "alternating"
                and x["rider"] == "wizard"
                and x["order"] == order
            ]
            self.assertEqual(len(main), 18)
            self.assertEqual(
                tuple(
                    sum(int(x[k]) for x in main) for k in ("east", "west", "observed")
                ),
                expected,
            )

    def test_only_paid_steps_keep_sight(self):
        item = next(
            q
            for q in pool("news")
            if "prior" in q and q["prior"].get("next", {}).get("stage") == "arrived"
        )
        eye = item["prior"]["next"]["eye"]
        board.check_eye("square", eye)
        bad = deepcopy(eye)
        bad["log"][2]["at"] = bad["log"][1]["at"]
        with self.assertRaises(grid_policy.RangeConflict):
            board.check_eye("square", bad)
        bad = deepcopy(eye)
        bad["course"]["marked"] = False
        with self.assertRaises(ValueError):
            board.check_eye("square", bad)

    def test_no_free_transfer_no_second_turn_and_no_extra_acid(self):
        values = pool("trail")
        positions = json.loads((ROOT / "trail.json").read_bytes())
        # Use the ordinary east route. Check the untouched receipt before
        # introducing a fault, so a different seed cannot pass the test.
        _, i, j = next(
            x
            for n, x in enumerate(positions)
            if n % 9 == 0
            and x[-1] is not None
            and values[x[-1]]["reason"] == "installed"
            and values[x[1]]["departed"]["points"][1][0] == 155
        )
        pre = values[i]
        r = values[j]
        role = pre["grasp"]["rider"]
        seed = 195733016
        report.audit.initiative(pre, r, seed, role)
        report.audit.crossings(
            "square",
            r,
            pre,
            role,
            seed,
            report.ledger.lanes.DEFAULT,
            {v[1]: v for v in r["ops"]},
        )
        idx = next(p for p, x in enumerate(r["record"]) if x["op"] == "turn")
        bad = deepcopy(r)
        bad["record"].insert(idx, bad["record"][idx])
        with self.assertRaises(ValueError):
            report.audit.initiative(pre, bad, seed, role)
        config = report.ledger.lanes.DEFAULT
        for change in ("acid", "owner"):
            bad = deepcopy(r)
            if change == "acid":
                idx = next(p for p, x in enumerate(bad["record"]) if x["op"] == "acid")
                bad["record"].insert(idx, bad["record"][idx])
            else:
                move = next(e for e in bad["ops"] if e[2] == "dens-walk")
                move[-1] = [z for z in move[-1] if z[0] != "B13-gem"]
            with self.assertRaises(ValueError):
                report.audit.crossings(
                    "square",
                    bad,
                    pre,
                    role,
                    seed,
                    config,
                    {v[1]: v for v in bad["ops"]},
                )

    def test_scout_paid_for_both_legs(self):
        data = pool("return")
        _, a, b = next(
            row
            for row in json.loads((ROOT / "return.json").read_bytes())
            if data[row[2]]["moves"]
        )
        item = {"probe": data[a], "retreat": data[b], "first": {"night": 86400}}
        key = ("return", "Wizard", "Bard", "inbound", "look", 316412004)
        report.survey.home("square", key, item)
        for what in ("clock", "cast", "pursuit", "extra"):
            bad = deepcopy(item)
            z = bad["retreat"]
            if what == "clock":
                z["jump"]["at"] -= 6
            if what == "cast":
                z["after"][3] += 1
            if what == "pursuit":
                z["log"][0]["last"] = 17
            if what == "extra":
                z["moves"][1][4] -= 5
            with self.assertRaises(ValueError):
                report.survey.home("square", key, bad)
